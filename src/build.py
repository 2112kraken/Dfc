# -*- coding: utf-8 -*-
import sys,os,json,html,shutil,hashlib
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from content import T,PRICE_VALUES,SCHEDULE,VIEW3D,INDEX
ROOT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..');SITE=os.path.join(ROOT,'site')
e=lambda s:html.escape(s,quote=True)
def v(p):  # метка по содержимому: после выпуска браузер не возьмёт старый файл из кеша
    return p+'?v='+hashlib.sha1(open(os.path.join(SITE,p),'rb').read()).hexdigest()[:8]
GEO='https://www.google.com/maps/search/?api=1&amp;query=50.3265789%2C30.6454282'
def pic(n,alt,b,sizes,cls='',lazy=True,ar=(1600,1067)):
    return f'<img{f" class={cls}" if cls else ""} src="{b}assets/img/{n}-800.webp" srcset="{b}assets/img/{n}-800.webp 800w, {b}assets/img/{n}-1600.webp 1600w" sizes="{sizes}" width="{ar[0]}" height="{ar[1]}" alt="{e(alt)}"{" loading=lazy decoding=async" if lazy else ""}>'
def header(t,b,home,otherhref):
    nav=''.join(f'<a href="{home}#{i}">{e(x)}</a>' for i,x in t['nav'])
    return f'''<a class="skip" href="#main">{e(t['skip'])}</a>
<header class="top" id="top">
  <a class="brand" href="{home or '#top'}" aria-label="{e(t['home'])}"><img src="{b}assets/img/icon.svg" width="56" height="56" alt=""></a>
  <nav id="nav" class="nav" aria-label="{e(t['menu'])}">{nav}</nav>
  <a class="lang" href="{otherhref}" hreflang="{t['other']}" lang="{t['other']}" data-view="{t['other']}" aria-label="{e(t['other_name'])}">{t['other_label']}</a>
  <a class="btn small" href="{home}#signup">{e(t['cta'])}</a>
  <button class="burger" id="burger" type="button" aria-expanded="false" aria-controls="nav" aria-label="{e(t['menu'])}"><i></i><i></i></button>
</header>'''
def footer(t,b,home,priv):
    return f'''<footer class="foot">
  <img src="{b}assets/img/logo.svg" width="190" height="188" alt="Dobro Fight Club" loading="lazy">
  <p>{e(t['foot_owner'])}</p>
  <p class="flinks"><a href="{priv}" data-view="{t['lang']}-privacy">{e(t['privacy'])}</a><a href="{home or ''}#top">{e(t['top'])}</a></p>
</footer>'''
def contact_rows(t):
    tag=f'<small class="tag">{e(t["soon_tag"])}</small>'
    return f'''<dl class="ways">
      <div><dt>{e(t['ct_mail'])}</dt><dd data-contact="email"><a href="mailto:support@dobro.kiev.ua">support@dobro.kiev.ua</a></dd></div>
      <div><dt>{e(t['ct_phone'])}</dt><dd data-contact="phone">+380 00 000 00 00 {tag}</dd></div>
      <div><dt>{e(t['ct_ig'])}</dt><dd data-contact="instagram">dobro.win {tag}</dd></div>
      <div><dt>{e(t['ct_tg'])}</dt><dd data-contact="telegram">dobro_win {tag}</dd></div>
    </dl>'''
def body(t,b,otherhref,priv):
    L=t['lang']
    posters=''.join(f'''<article class="poster">{pic(im,'',b,'(max-width:700px) 92vw, (max-width:1100px) 46vw, 24vw')}<div><h3>{e(h)}</h3><p>{e(p)}</p></div></article>''' for im,k,h,p in t['tr'])
    gal=''.join(f'<figure>{pic(n,t["viz"]+": "+c,b,"(max-width:700px) 86vw, 760px")}<figcaption>{e(c)}<button type="button" class="in3d" data-t3="{VIEW3D[n]}">{e(t["t3"]["go"])}</button></figcaption></figure>' for n,c in t['gal'])
    X=t['t3']
    flt=''.join(f'<button type="button" id="flt-{k}" data-f="{k}" aria-pressed="{"true" if k=="all" else "false"}">{e(x)}</button>' for k,x in t['flt'])
    cols=''
    for d,slots in zip(t['days'],SCHEDULE):
        it=''.join(f'<li data-k="{k}{" kids" if lv=="kids" else ""}"><b>{a}<span>–{z}</span></b><strong>{e(t["names"][k])}</strong><em>{e(t["lv"][lv])}</em></li>' for a,z,k,lv in slots)
        cols+=f'<div class="day"><h3>{"".join(f"<span>{e(x)}</span> " for x in d.split())}</h3>'+(f'<ul>{it}</ul>' if it else f'<p>{e(t["sun"])}</p>')+'</div>'
    gh=''.join(f'<span><b>{e(a)}</b> {e(h)}</span>' for a,h in t['gymhours'])
    prices=''.join(f'<li{" class=hot" if i==0 else ""}><div><strong>{e(n)}</strong><span>{e(s)}</span></div><b>{v.replace(" ","&nbsp;" if L=="uk" else ",")}<small> {e(t["cur"])}</small></b></li>' for i,((n,s),v) in enumerate(zip(t['pr'],PRICE_VALUES)))
    slots=''.join(f'<li><strong>{e(x)}</strong><span>{e(t["soon"])}</span></li>' for x in t['team_slots'])
    faq=''.join(f'<details{" open" if i==0 else ""}><summary>{e(q)}</summary><p>{e(a)}</p></details>' for i,(q,a) in enumerate(t['faq']))
    tape=''.join(f'<span>{e(x)}</span>' for x in t['tape'])
    dirs=''.join(f'<label class="chip"><input type="checkbox" id="d-{k}" name="dir[]" value="{k}"><span>{e(x)}</span></label>' for k,x in t['f_dirs'])
    ages=''.join(f'<option value="{k}">{e(x)}</option>' for k,x in t['f_age_opts'])
    h1=''.join(f'<span>{e(x)}</span> ' for x in t['h1'])
    return f'''{header(t,b,'',otherhref)}
<main id="main">
<section class="hero">
  <div class="fists" aria-hidden="true"><img class="fl" src="{b}assets/img/fist-l.svg" width="498" height="306" alt=""><img class="fr" src="{b}assets/img/fist-r.svg" width="474" height="295" alt=""></div>
  <h1>{h1}</h1>
  <div class="base">
    <p class="lead">{e(t['lead'])}</p>
    <div class="go"><a class="btn" href="#signup">{e(t['hero_btn'])}</a><small>{e(t['hero_note'])}</small></div>
    <p class="count"><span>{e(t['opens'])}</span><b id="days">{e(t['date'])}</b><span id="daysnote" data-date="{e(t['date'])}" data-till="{e(t['till'])}"></span></p>
  </div>
</section>
<div class="tape" aria-hidden="true"><p>{tape}</p></div>
<section class="wall" id="trainings">
  <h2>{e(t['tr_h'])}</h2>
  <div class="posters">{posters}</div>
</section>
<section class="kids">
  <div><h2>{e(t['kids_h'])}</h2></div>
  <div><p>{e(t['kids_p'])}</p><a class="btn dark" href="#signup" data-who="child">{e(t['kids_btn'])}</a></div>
</section>
<section class="club" id="club">
  <div class="facade">{pic('facade',t['viz']+': Dobro Fight Club',b,'100vw')}<div class="cap"><h2>{e(t['club_h'])}</h2><p>{e(t['club_p'])}</p></div></div>
  <div class="enter">{pic('cutaway',X['alt'],b,'100vw')}<div class="say"><h3>{e(X['h'])}</h3><p>{e(X['p'])}</p><div class="do"><button type="button" class="btn" id="open3d" data-t3="plan">{e(X['btn'])}</button><small>{e(X['size'])}</small></div></div></div>
  <div class="gal"><div class="track" id="track" tabindex="0" role="region" aria-label="{e(t['gal_label'])}">{gal}</div>
  <div class="arrows"><button type="button" id="prev" aria-label="{e(t['prev'])}">←</button><button type="button" id="next" aria-label="{e(t['next'])}">→</button></div></div>
</section>
<section class="sched paper" id="schedule">
  <div class="hd"><h2>{e(t['sch_h'])}</h2><p>{e(t['sch_p'])}</p><span class="stamp">{e(t['stamp'])}</span></div>
  <div class="flt" role="group" aria-label="{e(t['flt_label'])}">{flt}</div>
  <div class="week" id="week">{cols}</div>
  <p class="hours"><strong>{e(t['gymh'])}</strong>{gh}</p>
</section>
<section class="prices" id="prices">
  <div class="hd"><h2>{e(t['pr_h'])}</h2><p>{e(t['pr_p'])}</p><span class="stamp">{e(t['stamp'])}</span></div>
  <ul>{prices}</ul>
</section>
<section class="team paper" id="team">
  <div><h2>{e(t['team_h'])}</h2><p>{e(t['team_p'])}</p><p class="coach"><strong>{e(t['coach_h'])}</strong> {e(t['coach_p'])} <a href="mailto:support@dobro.kiev.ua">support@dobro.kiev.ua</a></p></div>
  <ul>{slots}</ul>
</section>
<section class="signup" id="signup">
  <div class="intro"><h2>{e(t['f_h'])}</h2><p>{e(t['f_p'])}</p><p class="big">{e(t['opens'])} <b>{e(t['date'])}</b></p></div>
  <form id="form" action="{b}api/signup.php" method="post" novalidate data-msgs="{e(json.dumps(t['msgs'],ensure_ascii=False))}">
    <p class="pv" id="pv" hidden>{e(t['msgs']['pv_note'])}</p>
    <input type="hidden" name="lang" value="{L}"><input type="hidden" name="elapsed" id="elapsed" value="">
    <fieldset class="who"><legend>{e(t['f_who'])}</legend>
      <label class="chip"><input type="radio" id="who-self" name="who" value="self" checked><span>{e(t['f_self'])}</span></label>
      <label class="chip"><input type="radio" id="who-child" name="who" value="child"><span>{e(t['f_child'])}</span></label>
      <p class="hint" id="whohint" data-self="{e(t['f_self_hint'])}" data-child="{e(t['f_child_hint'])}">{e(t['f_self_hint'])}</p></fieldset>
    <div class="f"><label for="name">{e(t['f_name'])}</label><input id="name" name="name" autocomplete="name" maxlength="80" required aria-describedby="e-name"><p class="err" id="e-name"></p></div>
    <div class="f"><label for="phone">{e(t['f_phone'])}</label><input id="phone" name="phone" type="tel" inputmode="tel" autocomplete="tel" maxlength="24" required aria-describedby="e-phone"><p class="err" id="e-phone"></p></div>
    <div class="f"><label for="email">{e(t['f_email'])}</label><input id="email" name="email" type="email" autocomplete="email" maxlength="120" aria-describedby="e-email"><p class="err" id="e-email"></p></div>
    <div class="f" id="agebox"><label for="age">{e(t['f_age'])}</label><select id="age" name="age" aria-describedby="e-age">{ages}</select><p class="err" id="e-age"></p></div>
    <fieldset class="wide"><legend>{e(t['f_dir'])}</legend>{dirs}</fieldset>
    <div class="f wide"><label for="msg">{e(t['f_msg'])}</label><textarea id="msg" name="msg" rows="3" maxlength="600" aria-describedby="e-msg"></textarea><p class="err" id="e-msg"></p></div>
    <div class="hp" aria-hidden="true"><label for="website">Website</label><input id="website" name="website" tabindex="-1" autocomplete="off"></div>
    <div class="f wide agree"><label><input type="checkbox" id="consent" name="consent" value="1" required aria-describedby="e-consent"><span id="consent-t" data-self="{e(t['f_consent'])}" data-child="{e(t['f_consent_child'])}">{e(t['f_consent'])}</span></label><a href="{priv}" data-view="{L}-privacy">{e(t['f_privacy'])}</a><p class="err" id="e-consent"></p></div>
    <div class="wide send"><button class="btn" id="send" data-idle="{e(t['f_send'])}" data-busy="{e(t['f_sending'])}">{e(t['f_send'])}</button><p id="status" role="status" aria-live="polite"></p></div>
  </form>
  <div class="done" id="done" hidden tabindex="-1"><h3 id="done-h"></h3><p id="done-p"></p><button type="button" class="btn dark" id="again">{e(t['msgs']['again'])}</button></div>
</section>
<section class="faq" id="faq"><h2>{e(t['faq_h'])}</h2><div>{faq}</div></section>
<section class="contacts paper" id="contacts">
  <div class="where"><h2>{e(t['ct_h'])}</h2><p class="place">{e(t['place'])}</p><p>{e(t['place_p'])}</p><p><a class="btn dark" href="{GEO}" target="_blank" rel="noopener">{e(t['map_btn'])}</a></p>
    {contact_rows(t)}</div>
  <figure class="map"><img src="{b}assets/img/map.webp" width="1440" height="1452" loading="lazy" alt="{e(t['map_alt'])}"><span class="pin" aria-hidden="true"><img src="{b}assets/img/icon.svg" width="60" height="60" alt=""></span><figcaption>© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a></figcaption></figure>
</section>
</main>
{footer(t,b,'',priv)}{window3d(t,b)}'''
def window3d(t,b):
    X=t['t3'];mb=''.join(f'<button type="button" data-m="{k}" aria-pressed="false">{e(x)}</button>' for k,x in X['modes'])
    return f'''
<dialog class="t3" id="t3" aria-labelledby="t3-where" data-src="{b}{v('assets/3d/club.bin')}" data-v="{v('assets/3d/club.js')[len('assets/3d/club.js'):]}" data-t="{e(json.dumps(X['js'],ensure_ascii=False))}">
  <div class="t3-top"><div><p id="t3-where" role="status">{e(X['h'])}</p><small>{e(X['note'])}</small></div><button type="button" id="t3-x" aria-label="{e(X['close'])}"><svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="3.4"><path d="M4 4l16 16M20 4L4 20"/></svg></button></div>
  <div class="t3-stage" id="t3-stage"><canvas id="t3-c" tabindex="0" role="application" aria-label="{e(X['canvas'])}"></canvas><div id="t3-pins" aria-hidden="true"></div><div id="t3-fade"></div>
    <button type="button" id="t3-map" hidden aria-label="{e(X['map'])}"></button><p id="t3-tip"></p>
    <div id="t3-load"><strong id="t3-lt">{e(X['js']['load'])}</strong><i id="t3-lb"></i></div></div>
  <div class="t3-bar"><div id="t3-rooms" role="group" aria-label="{e(X['rooms_l'])}"></div><div id="t3-modes">{mb}<button type="button" id="t3-tour">{e(X['js']['walk'])}</button></div></div>
</dialog>'''
def privacy(t,b,home,otherhref):
    bl=''.join(f'<h2>{e(h)}</h2><p>{e(p).replace("support@dobro.kiev.ua","<a href=mailto:support@dobro.kiev.ua>support@dobro.kiev.ua</a>")}</p>' for h,p in t['pv_blocks'])
    return f'''{header(t,b,home,otherhref).replace(f'data-view="{t["other"]}"',f'data-view="{t["other"]}-privacy"')}
<main id="main" class="doc paper"><h1>{e(t['pv_t'])}</h1>{bl}<p><a class="btn dark" href="{home}" data-view="{t['lang']}">{e(t['pv_back'])}</a></p></main>
{footer(t,b,home,'')}'''
NOINDEX='<meta name="robots" content="noindex, nofollow">'
def head(t,b,title,desc,path,alt,index=True):
    U='https://dobro.kiev.ua/'
    ld={"@context":"https://schema.org","@type":"SportsActivityLocation","name":"Dobro Fight Club","url":U,"email":"support@dobro.kiev.ua","image":U+"assets/img/og.jpg","logo":U+"assets/img/icon-512.png","address":{"@type":"PostalAddress","addressLocality":"Гнідин" if t['lang']=='uk' else "Hnidyn","addressRegion":"Київська область" if t['lang']=='uk' else "Kyiv Oblast","addressCountry":"UA"},"geo":{"@type":"GeoCoordinates","latitude":50.3265789,"longitude":30.6454282}}
    x=''
    if index: x=('' if INDEX else NOINDEX+'\n')+f'''<link rel="canonical" href="{U}{path}">
<link rel="alternate" hreflang="uk" href="{U}{alt[0]}"><link rel="alternate" hreflang="en" href="{U}{alt[1]}"><link rel="alternate" hreflang="x-default" href="{U}{alt[0]}">
<meta property="og:type" content="website"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{U}{path}"><meta property="og:image" content="{U}assets/img/og.jpg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:locale" content="{'uk_UA' if t['lang']=='uk' else 'en_US'}"><meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">{json.dumps(ld,ensure_ascii=False)}</script>'''
    else: x=NOINDEX
    return f'''<!DOCTYPE html>
<html lang="{t['lang']}">
<head>
<meta charset="utf-8">
<title>{e(title)}</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="{e(desc)}">
<meta name="theme-color" content="#0d0d0e">
{x}
<link rel="icon" href="{b}favicon.ico" sizes="48x48"><link rel="icon" href="{b}assets/img/icon-512.png" type="image/png"><link rel="apple-touch-icon" href="{b}assets/img/icon-180.png">
<link rel="preload" href="{b}assets/fonts/sofia-sans-xcond-900i.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{b}{v('assets/style.css')}">
</head>
<body>
'''
def tail(b): return f'\n<script src="{b}{v('assets/contacts.js')}"></script>\n<script src="{b}{v('assets/main.js')}"></script>\n</body>\n</html>\n'
def w(p,s):
    p=os.path.join(SITE,p);os.makedirs(os.path.dirname(p),exist_ok=True);open(p,'w',encoding='utf-8').write(s)
if __name__=='__main__':
    u,n=T['uk'],T['en']
    w('index.html',head(u,'',u['title'],u['desc'],'',('','en/'))+body(u,'','en/','privacy.html')+tail(''))
    w('en/index.html',head(n,'../',n['title'],n['desc'],'en/',('','en/'))+body(n,'../','../','privacy.html')+tail('../'))
    w('privacy.html',head(u,'',u['pv_t']+' · Dobro Fight Club',u['desc'],'privacy.html',('privacy.html','en/privacy.html'))+privacy(u,'','./','en/privacy.html')+tail(''))
    w('en/privacy.html',head(n,'../',n['pv_t']+' · Dobro Fight Club',n['desc'],'en/privacy.html',('privacy.html','en/privacy.html'))+privacy(n,'../','./','../privacy.html')+tail('../'))
    w('404.html',head(u,'/',u['nf'],u['desc'],'',None,False)+f'''<main class="nf"><img src="/assets/img/icon.svg" width="220" height="220" alt="Dobro Fight Club"><h1>{e(u['nf'])}</h1><p><a class="btn" href="/">{e(u['nf_btn'])}</a></p><p lang="en">{e(n['nf'])}. <a href="/en/">{e(n['nf_btn'])}</a></p></main>\n</body>\n</html>\n''')
    # Пошук: мета-тег на сторінках, заголовок сервера для всіх файлів, robots.txt і карта сайту.
    # Поки сайт закрито, robots.txt навмисно пускає роботів: інакше вони не побачать заборону noindex.
    sm=os.path.join(SITE,'sitemap.xml')
    if INDEX:
        w('robots.txt','User-agent: *\nDisallow: /api/\n\nSitemap: https://dobro.kiev.ua/sitemap.xml\n')
        w('sitemap.xml','<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+''.join(f'<url><loc>https://dobro.kiev.ua/{p}</loc></url>\n' for p in ('','en/','privacy.html','en/privacy.html'))+'</urlset>\n')
    else:
        w('robots.txt','# Сайт закрито від пошуку тегом noindex. Не додавайте сюди Disallow: робот тоді не побачить заборону.\nUser-agent: *\nDisallow:\n')
        if os.path.exists(sm): os.remove(sm)
    ht=open(os.path.join(SITE,'.htaccess'),encoding='utf-8').read()
    a,z='# >>> пошук (керує src/build.py)\n','# <<< пошук\n'
    k,m=ht.index(a)+len(a),ht.index(z)
    rule='' if INDEX else '<IfModule mod_headers.c>\n  Header always set X-Robots-Tag "noindex, nofollow"\n</IfModule>\n'
    w('.htaccess',ht[:k]+rule+ht[m:])
    print('ok, пошук:','відкрито' if INDEX else 'закрито')
