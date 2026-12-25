# Проверка видимости в поиске: собранные файлы совпадают с переключателем INDEX. Запуск: python3 tests/search.py
import os,re,sys
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..');sys.path.insert(0,R+'/src')
from content import INDEX
S=R+'/site/';bad=0
def T(n,c):
    global bad;print('OK  ' if c else 'FAIL',n);bad+=not c
rd=lambda p:open(S+p,encoding='utf-8').read()
pages=[os.path.relpath(os.path.join(r,f),S) for r,_,fs in os.walk(S) for f in fs if f.endswith('.html')]
T(f'страниц {len(pages)}',len(pages)==5)
for p in sorted(pages):
    no=bool(re.search(r'<meta name="robots" content="noindex, nofollow">',rd(p).split('</head>')[0]))
    T(f'{p}: noindex {no}',no==(not INDEX or p=='404.html'))
T('заголовок сервера',('X-Robots-Tag "noindex, nofollow"' in rd('.htaccess'))==(not INDEX))
T('карта сайта',os.path.exists(S+'sitemap.xml')==INDEX)
rb=rd('robots.txt');T('robots.txt не прячет noindex от роботов',('Sitemap:' in rb and '/api/' in rb) if INDEX else ('Sitemap:' not in rb and not re.search(r'^Disallow: *\S',rb,re.M)))
print('ошибок:',bad);sys.exit(bool(bad))
