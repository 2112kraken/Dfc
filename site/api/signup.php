<?php
/* Приём предзаписи: проверка, защита от спама, письмо и Telegram. */
declare(strict_types=1);
ini_set('display_errors', '0');
header('X-Content-Type-Options: nosniff');
header('Cache-Control: no-store');
header('X-Robots-Tag: noindex');

const DATA = __DIR__ . '/data';

function finish(int $code, array $body): void
{
    http_response_code($code);
    if (strpos($_SERVER['HTTP_ACCEPT'] ?? '', 'application/json') !== false) {
        header('Content-Type: application/json; charset=utf-8');
        echo json_encode($body, JSON_UNESCAPED_UNICODE);
        exit;
    }
    // Без JavaScript: простая страница с ответом
    $en = ($_POST['lang'] ?? '') === 'en';
    $ok = !empty($body['ok']);
    $text = $ok
        ? ($en ? 'You’re on the list. We’ll write when there’s news about the opening.' : 'Ви в списку. Напишемо, коли будуть новини про відкриття.')
        : ($en ? 'That didn’t send. Go back and check the name, phone and consent.' : 'Не вдалося надіслати. Поверніться і перевірте ім’я, телефон та згоду.');
    $back = $en ? '../en/#signup' : '../#signup';
    header('Content-Type: text/html; charset=utf-8');
    echo '<!DOCTYPE html><html lang="' . ($en ? 'en' : 'uk') . '"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Dobro Fight Club</title><link rel="stylesheet" href="../assets/style.css"><main class="nf"><h1>Dobro Fight Club</h1><p>' . $text . '</p><p><a class="btn" href="' . $back . '">' . ($en ? 'Back' : 'Назад') . '</a></p></main></html>';
    exit;
}

function note(string $what): void
{
    // Журнал сбоев, без личных данных
    $what = preg_replace('~bot\d+:[\w-]+~', 'bot***', $what);
    $f = DATA . '/errors.log';
    if (is_dir(DATA) && is_writable(DATA)) {
        if (is_file($f) && filesize($f) > 200000) {
            @unlink($f);
        }
        @file_put_contents($f, date('c') . ' ' . mb_substr((string) $what, 0, 300) . "\n", FILE_APPEND | LOCK_EX);
    }
    error_log('dobro signup: ' . $what);
}

function field(string $k, int $max): string
{
    $v = $_POST[$k] ?? '';
    if (!is_string($v) || !mb_check_encoding($v, 'UTF-8')) {
        return '';
    }
    $v = preg_replace('/[\x00-\x08\x0B\x0C\x0E-\x1F\x7F\x{200B}-\x{200F}\x{202A}-\x{202E}\x{2066}-\x{2069}]/u', '', $v);
    return trim(mb_substr((string) $v, 0, $max + 1));
}

/** Приводит номер к виду +380XXXXXXXXX, иностранные принимает с плюсом. Пустая строка = неверный. */
function phone(string $raw): string
{
    if ($raw === '' || preg_match('/[^\d\s()+\-.]/', $raw)) {
        return '';
    }
    $plus = (bool) preg_match('/^\s*(\+|00)/', $raw);
    $d = preg_replace('/\D/', '', $raw);
    if (strpos($d, '00') === 0) {
        $d = substr($d, 2);
    }
    if (preg_match('/^0*$/', $d)) {
        return '';
    }
    if (strpos($d, '380') === 0) {
        return strlen($d) === 12 ? '+' . $d : '';
    }
    if (!$plus) {
        return preg_match('/^0[1-9]\d{8}$/', $d) ? '+38' . $d : '';
    }
    return strlen($d) >= 8 && strlen($d) <= 15 && $d[0] !== '0' ? '+' . $d : '';
}

/** Счётчик за последний час. true = можно. Храним только отпечаток адреса, старше часа удаляем. */
function allowed(array $cfg): bool
{
    $dir = is_dir(DATA) && is_writable(DATA) ? DATA : sys_get_temp_dir();
    $fh = @fopen($dir . '/dobro-rate.php', 'c+');
    if (!$fh || !flock($fh, LOCK_EX)) {
        note('rate file is not writable');
        return true;
    }
    $raw = (string) stream_get_contents($fh);
    $s = json_decode(substr($raw, (int) strpos($raw, "\n") + 1), true);
    if (!is_array($s) || empty($s['salt'])) {
        $s = ['salt' => bin2hex(random_bytes(16)), 'hits' => []];
    }
    $now = time();
    $me = substr(hash_hmac('sha256', (string) ($_SERVER['REMOTE_ADDR'] ?? ''), $s['salt']), 0, 24);
    $s['hits'] = array_values(array_filter($s['hits'], static function ($h) use ($now) {
        return is_array($h) && $h[0] > $now - 3600;
    }));
    $mine = count(array_filter($s['hits'], static function ($h) use ($me) {
        return $h[1] === $me;
    }));
    $ok = $mine < (int) ($cfg['limit_per_ip'] ?? 8) && count($s['hits']) < (int) ($cfg['limit_per_all'] ?? 120);
    if ($ok) {
        $s['hits'][] = [$now, $me];
    }
    ftruncate($fh, 0);
    rewind($fh);
    fwrite($fh, "<?php exit; ?>\n" . json_encode($s));
    flock($fh, LOCK_UN);
    fclose($fh);
    return $ok;
}

function send_mail(array $cfg, string $subject, string $text, string $reply): bool
{
    require_once __DIR__ . '/lib/Exception.php';
    require_once __DIR__ . '/lib/PHPMailer.php';
    require_once __DIR__ . '/lib/SMTP.php';
    $m = new PHPMailer\PHPMailer\PHPMailer(true);
    try {
        $s = $cfg['smtp'] ?? [];
        if (!empty($s['host'])) {
            $m->isSMTP();
            $m->Host = (string) $s['host'];
            $m->Port = (int) ($s['port'] ?? 465);
            $m->SMTPSecure = (string) ($s['secure'] ?? 'ssl');
            $m->SMTPAuth = !empty($s['user']);
            $m->Username = (string) ($s['user'] ?? '');
            $m->Password = (string) ($s['pass'] ?? '');
            $m->Timeout = 12;
        } else {
            $m->isMail();
        }
        $m->CharSet = 'UTF-8';
        $m->setFrom((string) $cfg['mail_from'], 'Dobro Fight Club');
        $m->addAddress((string) $cfg['mail_to']);
        if ($reply !== '') {
            $m->addReplyTo($reply);
        }
        $m->Subject = $subject;
        $m->Body = $text;
        return $m->send();
    } catch (Throwable $e) {
        note('mail: ' . $e->getMessage());
        return false;
    }
}

function send_telegram(array $cfg, string $text): bool
{
    $t = $cfg['telegram'];
    // Адрес api можно подменить только переменной окружения сервера: нужно для проверок
    $base = getenv('DOBRO_TG_API') ?: 'https://api.telegram.org';
    $url = $base . '/bot' . $t['token'] . '/sendMessage';
    $data = json_encode(['chat_id' => $t['chat_id'], 'text' => mb_substr($text, 0, 4000), 'link_preview_options' => ['is_disabled' => true]], JSON_UNESCAPED_UNICODE);
    if (function_exists('curl_init')) {
        $c = curl_init($url);
        curl_setopt_array($c, [CURLOPT_POST => true, CURLOPT_POSTFIELDS => $data, CURLOPT_HTTPHEADER => ['Content-Type: application/json'], CURLOPT_RETURNTRANSFER => true, CURLOPT_CONNECTTIMEOUT => 5, CURLOPT_TIMEOUT => 10]);
        $r = curl_exec($c);
        $why = curl_error($c);
    } else {
        $r = @file_get_contents($url, false, stream_context_create(['http' => ['method' => 'POST', 'header' => 'Content-Type: application/json', 'content' => $data, 'timeout' => 10, 'ignore_errors' => true]]));
        $why = 'no answer';
    }
    $j = is_string($r) ? json_decode($r, true) : null;
    if (is_array($j) && !empty($j['ok'])) {
        return true;
    }
    note('telegram: ' . (is_array($j) ? (string) ($j['description'] ?? 'error') : $why));
    return false;
}

// ---------------------------------------------------------------- приём

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    header('Allow: POST');
    finish(405, ['ok' => false]);
}
$file = __DIR__ . '/config.php';
$cfg = is_readable($file) ? require $file : null;
if (!is_array($cfg)) {
    note('config.php is missing or not readable');
    finish(503, ['ok' => false, 'code' => 'off']);
}

// Форма должна прийти с нашего сайта
$from = $_SERVER['HTTP_ORIGIN'] ?? ($_SERVER['HTTP_REFERER'] ?? '');
$host = strtolower((string) parse_url($from, PHP_URL_HOST));
if ($host === '' || !in_array($host, $cfg['hosts'] ?? [], true)) {
    note('foreign or empty origin');
    finish(403, ['ok' => false]);
}

// Ловушки для ботов: скрытое поле и слишком быстрая отправка. Боту отвечаем «принято», но ничего не шлём.
$elapsed = $_POST['elapsed'] ?? '';
if (($_POST['website'] ?? '') !== '' || (is_string($elapsed) && ctype_digit($elapsed) && (int) $elapsed < 2500)) {
    finish(200, ['ok' => true]);
}

$child = ($_POST['who'] ?? '') === 'child';
$name = preg_replace('/\s+/u', ' ', field('name', 80));
$tel = phone(field('phone', 24));
$mail = field('email', 120);
$age = field('age', 10);
$msg = field('msg', 600);
$ages = ['4-6' => '4–6 років', '7-9' => '7–9 років', '10-12' => '10–12 років', '13-17' => '13–17 років'];
$dirs = ['box' => 'бокс', 'martial' => 'єдиноборства', 'gym' => 'тренажерний зал', 'func' => 'функціонал'];
$links = static function (string $s): int {
    return (int) preg_match_all('~https?://|www\.|t\.me/~i', $s);
};

$bad = [];
if (mb_strlen($name) < 2 || mb_strlen($name) > 80 || $links($name) > 0) {
    $bad[] = 'name';
}
if ($tel === '') {
    $bad[] = 'phone';
}
if ($mail !== '' && (mb_strlen($mail) > 120 || !filter_var($mail, FILTER_VALIDATE_EMAIL))) {
    $bad[] = 'email';
}
if ($child && !isset($ages[$age])) {
    $bad[] = 'age';
}
if (mb_strlen($msg) > 600 || $links($msg) > 1) {
    $bad[] = 'msg';
}
if (($_POST['consent'] ?? '') !== '1') {
    $bad[] = 'consent';
}
if ($bad) {
    finish(422, ['ok' => false, 'errors' => $bad]);
}
if (!allowed($cfg)) {
    finish(429, ['ok' => false, 'code' => 'many']);
}

$want = [];
foreach ((array) ($_POST['dir'] ?? []) as $k) {
    if (is_string($k) && isset($dirs[$k])) {
        $want[$k] = $dirs[$k];
    }
}
$rows = [
    'Кого записують: ' . ($child ? 'дитину, ' . $ages[$age] : 'себе'),
    ($child ? 'Ім’я батьків: ' : 'Ім’я: ') . $name,
    'Телефон: ' . $tel,
    'Пошта: ' . ($mail !== '' ? $mail : 'не вказали'),
    'Цікавить: ' . ($want ? implode(', ', $want) : 'не вказали'),
];
if ($msg !== '') {
    $rows[] = 'Коментар: ' . $msg;
}
$rows[] = 'Мова сайту: ' . (($_POST['lang'] ?? '') === 'en' ? 'англійська' : 'українська');
$rows[] = 'Згода на обробку даних: так, ' . (new DateTime('now', new DateTimeZone('Europe/Kyiv')))->format('d.m.Y H:i') . ' за Києвом';
$text = implode("\n", $rows);

$useTg = !empty($cfg['telegram']['token']) && !empty($cfg['telegram']['chat_id']);
$useMail = !empty($cfg['mail_to']) && !empty($cfg['mail_from']);
if (!$useTg && !$useMail) {
    note('neither mail nor telegram is set up');
    finish(503, ['ok' => false, 'code' => 'off']);
}

$tg = $useTg && send_telegram($cfg, "Нова заявка на сайті\n\n" . $text);
$ml = $useMail && send_mail($cfg, 'Нова заявка: ' . $name . ($child ? ' (дитина)' : ''), $text . ($useTg && !$tg ? "\n\nУвага: у Telegram ця заявка не дійшла." : ''), $mail);
if ($tg && $useMail && !$ml) {
    send_telegram($cfg, 'Увага: лист із цією заявкою на пошту не пішов. Заявка є лише тут, у чаті.');
}
if (!$tg && !$ml) {
    finish(502, ['ok' => false, 'code' => 'fail']);
}
finish(200, ['ok' => true]);
