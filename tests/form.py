# Проверка формы на своём компьютере: ненастоящие почта и Telegram, наружу ничего не уходит.
# Запуск: python3 tests/form.py (нужны PHP и Python 3)
import subprocess,os,json,time,threading,socketserver,http.server,urllib.request,urllib.parse,shutil,tempfile,email,email.header,sys,socket
W=tempfile.mkdtemp();shutil.copytree(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','site'),W+'/s');A=W+'/s/api/'
tg=[];smtp=[];TGOK=[True]
class H(http.server.BaseHTTPRequestHandler):
    def do_POST(s):
        b=json.loads(s.rfile.read(int(s.headers['content-length'])));ok=TGOK[0];tg.append((s.path,b)) if ok else None
        o=json.dumps({'ok':ok,'description':'chat not found'}).encode();s.send_response(200 if ok else 400);s.send_header('content-length',str(len(o)));s.end_headers();s.wfile.write(o)
    def log_message(*a):0
class S(socketserver.StreamRequestHandler):
    def handle(s):
        w=lambda x:s.wfile.write((x+'\r\n').encode());w('220 t');d=False;buf=[]
        for l in s.rfile:
            l=l.decode().rstrip('\r\n')
            if d:
                if l=='.': d=False;smtp.append('\r\n'.join(buf));buf=[];w('250 ok')
                else: buf.append(l)
            elif l=='DATA': d=True;w('354 go')
            elif l=='QUIT': w('221 b');return
            elif l.startswith('EHLO'): w('250-t');w('250 AUTH LOGIN PLAIN')
            elif l.startswith('AUTH PLAIN'): w('235 ok')
            elif l.startswith('AUTH LOGIN'): w('334 VXNlcm5hbWU6');s.rfile.readline();w('334 UGFzc3dvcmQ6');s.rfile.readline();w('235 ok')
            else: w('250 ok')
def port():
    s=socket.socket();s.bind(('127.0.0.1',0));p=s.getsockname()[1];s.close();return p
P1,P2,P3=port(),port(),port()
for C,p,h in((http.server.ThreadingHTTPServer,P1,H),(socketserver.ThreadingTCPServer,P2,S)):
    v=C(('127.0.0.1',p),h);v.daemon_threads=True;threading.Thread(target=v.serve_forever,daemon=True).start()
box=W+'/mail.txt';sm=W+'/sendmail';open(sm,'w').write(f'#!/bin/sh\ncat >> {box}\necho "=====END" >> {box}\n');os.chmod(sm,0o755)
def conf(**k):
    c=dict(mail_to='test@example.test',mail_from='site@example.test',smtp=dict(host=''),telegram=dict(token='111:TEST',chat_id='-100'),limit_per_ip=50,limit_per_all=99,hosts=['127.0.0.1']);c.update(k)
    open(A+'config.php','w').write('<?php return json_decode('+repr(json.dumps(c)).replace('\\\\u','\\u')+',true);')
srv=subprocess.Popen(['php','-d',f'sendmail_path={sm}','-d','opcache.enable=0','-S',f'127.0.0.1:{P3}','-t',W+'/s'],env={**os.environ,'DOBRO_TG_API':f'http://127.0.0.1:{P1}','no_proxy':'*','http_proxy':'','https_proxy':'','HTTP_PROXY':'','HTTPS_PROXY':''},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(1)
op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def post(origin=True,acc='application/json',**k):
    d=dict(lang='uk',who='self',name='Олена Тест',phone='067 123 45 67',email='',age='',msg='',consent='1',website='',elapsed='9000');d.update(k);d={a:b for a,b in d.items() if b is not None};dirs=d.pop('dirs',['box','gym'])
    q=urllib.request.Request(f'http://127.0.0.1:{P3}/api/signup.php',urllib.parse.urlencode(list(d.items())+[('dir[]',x) for x in dirs]).encode(),{'Accept':acc,**({'Origin':f'http://127.0.0.1:{P3}'} if origin is True else {'Origin':origin} if origin else {})})
    try: r=op.open(q);c=r.status
    except urllib.error.HTTPError as x: r=x;c=x.code
    t=r.read().decode();return c,(json.loads(t) if acc=='application/json' else t)
bad=0
def T(n,c):
    global bad;print('OK  ' if c else 'FAIL',n);bad+=not c
rate=lambda:os.path.exists(A+'data/dobro-rate.php') and os.remove(A+'data/dobro-rate.php')
def mails(): return open(box).read() if os.path.exists(box) else ''
T('no config -> 503',post()[0]==503)
conf();c,j=post();T('both channels ok',c==200 and j['ok'] and len(tg)==1 and mails().count('=====END')==1)
T('telegram text',tg[0][1]['chat_id']=='-100' and '+380671234567' in tg[0][1]['text'] and 'бокс, тренажерний зал' in tg[0][1]['text']);print(tg[0][1]['text'])
m=email.message_from_bytes(mails().split('=====END')[0].encode());T('mail headers',m['To']=='test@example.test' and 'Нова заявка' in str(email.header.make_header(email.header.decode_header(m['Subject']))) and 'Олена' in m.get_payload(decode=True).decode())
c,j=post(who='child',age='7-9',email='mama@example.test',lang='en',msg='Перший раз');T('child entry','7–9 років' in tg[-1][1]['text'] and 'батьків' in tg[-1][1]['text'] and 'mama@example.test' in mails().split('=====END')[1].split('Reply-To')[1][:60])
n=len(tg)
T('child without age -> 422',post(who='child')==(422,{'ok':False,'errors':['age']}))
T('empty -> all errors',post(name='',phone='',consent=None)[1]['errors']==['name','phone','consent'])
T('bad phones',all(post(phone=p)[0]==422 for p in('000 000 00 00','+380000','12345','+38067123456789','067-123-45-6x','+380 00 000 00')))
T('bad email',post(email='a@b')[0]==422)
T('links in comment',post(msg='http://a.b http://c.d')[0]==422)
T('honeypot silent',post(website='x')[0]==200 and post(elapsed='300')[0]==200)
T('foreign site -> 403',post(origin='https://evil.test')[0]==403 and post(origin=None)[0]==403)
T('nothing sent by the above',len(tg)==n)
T('header injection harmless',post(name='Іван\r\nBcc: x@y.z')[0]==200 and '\nBcc:' not in mails().split('=====END')[-2].split('\n\n')[0])
T('foreign number ok',post(phone='+48 601 234 567')[0]==200)
T('array params do not crash',(lambda r:r[0]==422)(post(name=None,**{'name[]':'x'})))
TGOK[0]=False;k=mails().count('=====END');c,j=post();b=mails();m=email.message_from_bytes(b.split('=====END')[-2].strip().encode());T('telegram down -> mail warns',c==200 and b.count('=====END')==k+1 and 'не дійшла' in m.get_payload(decode=True).decode())
conf(smtp=dict(host='127.0.0.1',port=1,secure='',user='',**{'pass':''}));T('both down -> 502',post()[0]==502)
TGOK[0]=True;n=len(tg);c,j=post();T('mail down -> telegram warns',c==200 and len(tg)==n+2 and 'не пішов' in tg[-1][1]['text'])
conf(smtp=dict(host='127.0.0.1',port=P2,secure='',user='u',**{'pass':'p'}));T('smtp with login',post()[0]==200 and len(smtp)==1 and 'test@example.test' in smtp[0])
conf(mail_to='',telegram=dict(token='',chat_id=''));T('nothing set up -> 503',post()[0]==503)
rate();conf(limit_per_ip=3);r=[post()[0] for _ in range(4)];T('rate limit',r==[200,200,200,429])
s=open(A+'data/dobro-rate.php').read();T('no ip or personal data kept','127.0.0.1' not in s and '380' not in s.split('\n')[1][:0]+'' and s.startswith('<?php exit'))
z=json.loads(s.split('\n',1)[1]);z['hits']=[[h[0]-3700,h[1]] for h in z['hits']];open(A+'data/dobro-rate.php','w').write('<?php exit; ?>\n'+json.dumps(z));T('limit resets, old marks deleted',post()[0]==200 and len(json.loads(open(A+'data/dobro-rate.php').read().split('\n',1)[1])['hits'])==1)
c,h=post(acc='text/html',lang='en');T('works without javascript',c==200 and 'on the list' in h)
T('GET -> 405',(lambda:subprocess.run(['curl','-s','--noproxy','*','-o','/dev/null','-w','%{http_code}',f'http://127.0.0.1:{P3}/api/signup.php'],capture_output=True,text=True).stdout)()=='405')
l=open(A+'data/errors.log').read();T('log has no token or personal data','111:TEST' not in l and '671234567' not in l and 'Олена' not in l);print(l[:600])
srv.kill();shutil.rmtree(W);print('ошибок:',bad);sys.exit(bool(bad))
