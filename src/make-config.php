<?php
// Собирает site/api/config.php из переменных окружения. Пустое значение = способ выключен.
$c = require __DIR__ . '/../site/api/config.example.php';
$e = static function (string $k): string { return trim((string) getenv($k)); };
$port = (int) ($e('SMTP_PORT') ?: 465);
$c['smtp'] = ['host' => $e('SMTP_HOST'), 'port' => $port, 'secure' => $port === 587 ? 'tls' : 'ssl', 'user' => $e('SMTP_USER'), 'pass' => (string) getenv('SMTP_PASS')];
$c['telegram'] = ['token' => $e('TELEGRAM_TOKEN'), 'chat_id' => $e('TELEGRAM_CHAT_ID')];
echo "<?php\nreturn " . var_export($c, true) . ";\n";
