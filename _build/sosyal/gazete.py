#!/usr/bin/env python3
"""Çiftçi Gündemi "Gazete" haber videosu (1080x1920, 25 fps). Onay: Kıymet, 16 Aralık 2026.

Kullanım (depo kökünden):  python3 _build/sosyal/gazete.py spec.json
Çıktı: <cikti>/<id>/video.mp4 ve kapak.jpg

Ortak alanlar
  id, cikti (/tmp/sosyal), muzik (uzun mp3)
  yer        "UŞAK, ÇAMYUVA KÖYÜ"
  kapak      2-3 kısa satır; kapak_alt: tek cümle
  baslik     1-2 satır
  kisi       ["Ad Soyad","çiftçi"] (konuşan kişi) ya da ["Hisarcık, Kütahya",""] (görüntü açıklaması)
  rakam      [[t0,t1,"9","ihlalli geçiş kaydı"],...]  isteğe bağlı; yalnızca haberdeki gerçek rakamlar

1) KONUŞMALI VİDEO: konuşan kişinin kendi sesi
  src        video (boşsa haberin `video` alanı)
  ust        [[kaynak_sn, süre],...]  konuşma bölümleri; ilki en çarpıcı söz
  cx, zum    konuşanın yatay konumu (1920 ölçeğinde), yakınlık listesi
  kapak_v    [sn, cx] kapakta oynayan görüntü
  alt        [[kaynak_sn, süre, cx],...]  detay görüntüler (cx=0: sol yaslı tam yazı/ekran görüntüsü)
2) SESLENDİRMELİ: konuşma yoksa; ses (mp3) verilir
  ses        seslendirme mp3
  foto       [["yol", x],...]  x: 0-1 yatay kadraj (boşsa haberin `gorsel` alanı)  ya da  ust (video bölümleri)
  metin      [[t0,t1,"cümle"],...]  alt solda sırayla görünen kısa cümleler (ya da alt)
"""
import datetime,json,subprocess,sys
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
KOK=Path(__file__).resolve().parents[2]; DS=Path(__file__).resolve().parent/'gazete_dosya'
W,H,FPS=1080,1920,25; KIR='#b3261e'; D,G,K=2.4,.4,6.5
UST=(0,480,1080,700); ALT=(60,1272,610,470); KAP=(60,840,960,760)
AY='Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık'.split(); GUN='Pazartesi Salı Çarşamba Perşembe Cuma Cumartesi Pazar'.split()
def yuz(ad,dosya,w):
    return ''.join(f"@font-face{{font-family:{ad};font-weight:{w};src:url({(DS/f'{dosya}-{s}-{w}-normal.woff2').as_uri()});unicode-range:{u}}}" for s,u in(('latin-ext','U+0100-0130,U+0132-02FF,U+1E00-1EFF'),('latin','U+0000-00FF,U+0131,U+2000-206F,U+20BA')))
CSS=yuz('Nar','archivo-narrow',700)+yuz('Ser','source-serif-4',700)+yuz('Ser','source-serif-4',900)+'*{box-sizing:border-box;margin:0}body{width:1080px;height:1920px;position:relative;overflow:hidden}.a{position:absolute}.s{white-space:nowrap}'
SIG='''()=>document.querySelectorAll('[data-g]').forEach(e=>{let n=parseFloat(getComputedStyle(e).fontSize);const g=+e.dataset.g,y=+(e.dataset.y||1e4);while(n>24&&(e.scrollWidth>g||e.scrollHeight>y)){n-=2;e.style.fontSize=n+'px'}})'''
def sayfalar(s,o):
    t=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))); tr=s.get('tarih') or [f'{t.day} {AY[t.month-1]} {t.year}',GUN[t.weekday()]]
    lg=(KOK/'assets/logo-yatay.svg').as_uri(); kag='background:#f5f0e3;color:#1b1a17'; cz='border-top:8px solid #1b1a17;border-bottom:2px solid #1b1a17;height:16px'
    b=f'<img class="a" src="{lg}" style="left:60px;top:70px;width:620px"><div class="a" style="right:60px;top:86px;text-align:right;font:700 32px/1.35 Nar">{tr[0]}<br>{tr[1]}</div><div class="a" style="left:60px;right:60px;top:212px;{cz}"></div>'
    n=len(s['kapak']); kp=156 if n>=3 else 190
    kisi=f'<span style="color:{KIR}">{s["kisi"][0]}</span>'+(f', {s["kisi"][1]}' if s['kisi'][1] else '')
    P={'kapak':(kag,b+f'<div class="a" style="left:60px;top:262px;font:700 40px Nar;color:{KIR};letter-spacing:1px">{s["yer"]}</div><div class="a s" data-g="990" style="left:60px;width:990px;top:330px;font:900 {kp}px/1.02 Ser;letter-spacing:-.026em">{"<br>".join(s["kapak"])}</div><div class="a" data-g="960" data-y="200" style="left:60px;width:960px;top:1628px;font:700 50px/1.25 Ser">{s["kapak_alt"]}</div>'),
    'ic':(kag,b+f'<div class="a s" data-g="990" style="left:60px;width:990px;top:258px;font:900 90px/1.04 Ser;letter-spacing:-.022em">{"<br>".join(s["baslik"])}</div><div class="a" style="left:60px;top:1198px;font:700 46px Nar">{kisi}</div><div class="a" style="left:60px;right:60px;top:1780px;border-top:2px solid #1b1a17;padding-top:18px;font:700 42px Nar">Haberin tamamı: ciftcigundemi.com</div>'),
    'son':(kag,f'<img class="a" src="{lg}" style="left:120px;top:330px;width:840px"><div class="a" style="left:60px;right:60px;top:520px;{cz}"></div><div class="a" style="left:60px;top:600px;font:700 72px/1.15 Ser">Gündem haberlerini<br>kaçırmamak için</div>'),
    'son2':('',f'<div class="a" style="left:60px;top:790px;font:900 236px/.94 Ser;letter-spacing:-8px;color:{KIR}">Takipte<br>kalın.</div>'),
    'son3':('','<div class="a" style="left:60px;right:60px;top:1330px;border-top:2px solid #1b1a17;padding-top:36px;font:700 62px/1.5 Nar;color:#1b1a17"><span style="display:inline-block;width:280px;color:#1877f2">Facebook</span>/ciftcigundemicom<br><span style="display:inline-block;width:280px;color:#2f7d32">Site</span>ciftcigundemi.com</div>')}
    for i,(_,_,r,a) in enumerate(s.get('rakam',[])):
        P[f'r{i}']=('',f'<div class="a" style="left:712px;top:1272px;width:308px;border-top:8px solid {KIR};padding-top:18px"><div class="s" data-g="308" style="width:308px;font:900 {240 if len(r)<2 else 190 if len(r)<3 else 124}px/.9 Ser;letter-spacing:-.03em;color:{KIR}">{r}</div><div style="font:700 44px/1.18 Nar;margin-top:20px;color:#1b1a17">{a}</div></div>')
    gen=610 if s.get('rakam') else 960
    for i,(_,_,m) in enumerate(s.get('metin',[])):
        P[f'm{i}']=('',f'<div class="a" data-g="{gen}" data-y="470" style="left:60px;top:1272px;width:{gen}px;border-top:2px solid #1b1a17;padding-top:22px;font:700 {60 if gen<700 else 76}px/1.2 Ser;color:#1b1a17">{m}</div>')
    with sync_playwright() as p:
        br=p.chromium.launch(); pg=br.new_page(viewport=dict(width=W,height=H)); t=o/'_s.html'
        for k,(st,h) in P.items():
            t.write_text(f'<meta charset=utf8><style>{CSS}</style><body style="{st}">{h}'); pg.goto(t.as_uri()); pg.evaluate('document.fonts.ready.then(()=>1)'); pg.evaluate(SIG); pg.wait_for_timeout(120); pg.screenshot(path=str(o/f'{k}.png'),omit_background=True)
def sure(p): return float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(p)]))
def uret(s):
    h=next(x for x in json.load(open(KOK/'data/haberler.json'))['haberler'] if x['id']==s['id']); o=Path(s.get('cikti','/tmp/sosyal'))/s['id']; o.mkdir(parents=True,exist_ok=True)
    ses=s.get('ses'); ust=s.get('ust'); src=None
    if ust or s.get('alt') or s.get('kapak_v'):
        ham=s.get('src') or str(KOK/h['video']); src=str(o/'src.mp4')
        subprocess.run(['ffmpeg','-v','error','-y','-i',ham,'-vf','scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1080,unsharp=5:5:0.5','-c:v','libx264','-preset','veryfast','-crf','16','-c:a','aac','-b:a','192k',src],check=True)
    foto=s.get('foto') or ([] if ust else [[str(KOK/h['gorsel']),.5]])
    T=round(sure(ses)+.5,2) if ses else round(sum(x[1] for x in ust),2)
    if not 12<=T<=60: sys.exit(f'Süre uygun değil: {T} sn')
    if not s.get('alt') and not s.get('metin'): sys.exit('alt ya da metin gerekli')
    sayfalar(s,o); X=T+K-.3; I=[]; f=[]
    def ek(*a): I.append(a); return len(I)-1
    png=lambda n,t: ek('-loop','1','-framerate',str(FPS),'-t',f'{t:.2f}','-i',str(o/f'{n}.png'))
    def kirp(b,cx,z=1,yb=.4):
        w,hh=b[2:]; ch=int(1080/z)//2*2; cw=int(ch*w/hh)//2*2
        if cw>1920: cw=1920; ch=int(cw*hh/w)//2*2
        x=int(max(0,min(1920-cw,cx-cw/2))); return f"fps={FPS},crop={cw}:{ch}:{x}:{int((1080-ch)*yb)},scale={w}:{hh}:flags=lanczos,setsar=1,format=yuv420p,setpts=PTS-STARTPTS"
    def resim(yol,x,b,sn,ad,yon=1):   # yavaş yakınlaşan fotoğraf
        w,hh=b[2:]; im=Image.open(yol if Path(yol).is_absolute() else KOK/yol).convert('RGB'); r=w/hh; iw,ih=im.size
        if iw/ih>r: cw=round(ih*r); l=round((iw-cw)*x); im=im.crop((l,0,l+cw,ih))
        else: ch=round(iw/r); t=round((ih-ch)*.35); im=im.crop((0,t,iw,t+ch))
        p=o/f'{ad}.png'; im.resize((w*3,hh*3),Image.LANCZOS).save(p); n=max(2,round(sn*FPS)); z=f'1+0.08*on/{n}' if yon>0 else f'1.08-0.08*on/{n}'
        return ek('-i',str(p)),f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={w}x{hh}:fps={FPS},setsar=1,format=yuv420p"
    u=''
    if ust:
        for j,(t,d) in enumerate(ust):
            i=ek('-ss',str(t),'-t',str(d),'-i',src); f.append(f"[{i}:v]{kirp(UST,s.get('cx',960),s.get('zum',[1])[j%len(s.get('zum',[1]))])}[t{j}]"); u+=f'[t{j}]'
            if not ses: f.append(f"[{i}:a]aresample=48000,afade=t=in:d=0.04,afade=t=out:st={d-.06:.3f}:d=0.06,asetpts=PTS-STARTPTS[a{j}]"); u+=f'[a{j}]'
        f.append(f"{u}concat=n={len(ust)}:v=1:a={0 if ses else 1}[uv]"+('' if ses else '[s0]'))
    else:
        sn=T/len(foto)
        for j,(y,x) in enumerate(foto):
            i,z=resim(y,x,UST,sn,f'f{j}',1 if j%2==0 else -1); f.append(f'[{i}:v]{z}[t{j}]'); u+=f'[t{j}]'
        f.append(f"{u}concat=n={len(foto)}:v=1:a=0[uv]")
    if ses: f.append(f"[{ek('-i',str(ses))}:a]aresample=48000,apad,atrim=0:{T}[s0]")
    f.append("[s0]highpass=f=90,loudnorm=I=-15:TP=-1.5:LRA=9,aresample=48000[ses]")
    f.append(f"[{png('ic',T)}:v]setsar=1,format=yuv420p[p];[p][uv]overlay={UST[0]}:{UST[1]}:eof_action=repeat[v0]"); c='v0'
    if s.get('alt'):
        u=''
        for j,(t,d,cx) in enumerate(s['alt']):
            i=ek('-ss',str(t),'-t',str(d),'-i',src); z=kirp(ALT,cx) if cx else f'fps={FPS},crop=1446:1080:22:0,scale=610:456:flags=lanczos,pad=610:470:0:7:color=0xaeb6dc,setsar=1,format=yuv420p,setpts=PTS-STARTPTS'; f.append(f"[{i}:v]{z}[b{j}]"); u+=f'[b{j}]'
        f.append(f"{u}concat=n={len(s['alt'])}:v=1:a=0[av];[{c}][av]overlay={ALT[0]}:{ALT[1]}:eof_action=repeat[v1]"); c='v1'
    for ad,L in(('r',s.get('rakam',[])),('m',s.get('metin',[]))):
        for k,x in enumerate(L):
            t0,t1=x[0],min(x[1],T); i=png(f'{ad}{k}',T); kay=f"max(0,0.3-(t-{t0}))*160"
            f.append(f"[{i}:v]fade=t=in:st={t0}:d=0.25:alpha=1[{ad}{k}];[{c}][{ad}{k}]overlay=x='{kay if ad=='r' else 0}':y='{0 if ad=='r' else kay}':enable='between(t,{t0},{t1-.001})'[w{ad}{k}]"); c=f'w{ad}{k}'
    f.append(f"color=c=0xb3261e:s=960x8:r={FPS}:d={T:.2f}[ck];[{c}][ck]overlay=x='-900+960*t/{T:.2f}':y=212[c1];[{png('ic',T)}:v]crop=60:8:0:212,setsar=1[sol];[c1][sol]overlay=0:212[ic]")
    if s.get('kapak_v'): i=ek('-ss',str(s['kapak_v'][0]),'-t',str(D),'-i',src); z=kirp(KAP,s['kapak_v'][1])
    else:
        y,x=foto[0] if foto else [str(KOK/h['gorsel']),.5]; i,z=resim(y,x,KAP,D,'fk')
    f.append(f"[{png('kapak',D)}:v]setsar=1,format=yuv420p[kp];[{i}:v]{z}[kv];[kp][kv]overlay={KAP[0]}:{KAP[1]},drawbox=x=iw-4:y=0:w=4:h=ih:color=0xcfc6ae:t=fill[k1];[ic][k1]overlay=x='if(lt(t,{D-G}),0,-W*pow((t-{D-G})/{G},2))':y=0:eof_action=pass,trim=0:{T:.2f},setpts=PTS-STARTPTS,setsar=1,fps={FPS},format=yuv420p[ana]")
    a,b,e=png('son',K),png('son2',K),png('son3',K)
    f.append(f"[{a}:v]setsar=1,format=yuv420p[q0];[{b}:v]fade=t=in:st=1.6:d=0.3:alpha=1[q1];[q0][q1]overlay=0:'max(0,1.9-t)*120*gte(t,1.6)'[q2];[{e}:v]fade=t=in:st=2.6:d=0.4:alpha=1[q3];[q2][q3]overlay,setsar=1,fps={FPS},format=yuv420p[son];[ana][son]xfade=transition=slideleft:duration=0.3:offset={T-.3:.2f}[v]")
    m=ek('-stream_loop','-1','-i',s['muzik']); k=ek('-i',str(DS/'kapanis_ses.mp3')); ms=int((T+.5)*1000)
    f.append(f"[{m}:a]aresample=48000,atrim=0:{X:.2f},volume='if(lt(t,{T:.2f}),0.10,0.2)':eval=frame,afade=t=out:st={X-1.2:.2f}:d=1.2[mz];[{k}:a]aresample=48000,adelay={ms}|{ms},volume=1.25[k2];[ses][mz][k2]amix=inputs=3:duration=longest:normalize=0,alimiter=limit=0.89,atrim=0:{X:.2f}[au]")
    out=o/'video.mp4'; kb=min(1750,int(9.2e6*8/X/1000-140))   # yükleme sınırı 10 MB
    subprocess.run(['ffmpeg','-v','error','-y',*[y for x in I for y in x],'-filter_complex',';'.join(f),'-map','[v]','-map','[au]','-t',f'{X:.2f}','-c:v','libx264','-profile:v','high','-pix_fmt','yuv420p','-preset','medium','-b:v',f'{kb}k','-maxrate',f'{int(kb*1.4)}k','-bufsize',f'{kb*3}k','-c:a','aac','-b:a','128k','-ar','48000','-movflags','+faststart',str(out)],check=True)
    subprocess.run(['ffmpeg','-v','error','-y','-ss','0.6','-i',str(out),'-frames:v','1','-q:v','2',str(o/'kapak.jpg')],check=True)
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(out),'-vf',f'fps=1/{X/8:.2f},scale=400:-1,tile=8x1','-frames:v','1',str(o/'kontrol.jpg')],check=True)
    print(json.dumps(dict(video=str(out),kapak=str(o/'kapak.jpg'),kontrol=str(o/'kontrol.jpg'),sure=round(X,2),mb=round(out.stat().st_size/1e6,1)),ensure_ascii=False))
if __name__=='__main__': uret(json.load(open(sys.argv[1])))
