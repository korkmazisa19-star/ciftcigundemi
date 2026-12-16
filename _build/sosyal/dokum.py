#!/usr/bin/env python3
"""Videodaki Türkçe konuşmanın zamanlı dökümü. Kullanım: dokum.py video.mp4 [başlangıç bitiş]
Model ilk kullanımda iner (whisper-small, sherpa-onnx). Döküm hatalı olabilir; ad ve rakamı haber metninden doğrula."""
import os,re,subprocess,sys
from pathlib import Path
A=Path(os.environ.get('ASR_DIR','/tmp/asr')); M=A/'sherpa-onnx-whisper-small'
try: import sherpa_onnx,soundfile as sf
except ImportError: subprocess.run([sys.executable,'-m','pip','install','-q','--break-system-packages','sherpa-onnx','soundfile'],check=True); import sherpa_onnx,soundfile as sf
if not M.exists():
    A.mkdir(parents=True,exist_ok=True); subprocess.run('curl -fsSL -o m.tar.bz2 https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-whisper-small.tar.bz2 && tar xjf m.tar.bz2 && rm m.tar.bz2',shell=True,check=True,cwd=A)
v=sys.argv[1]; t0=float(sys.argv[2]) if len(sys.argv)>3 else 0; ek=['-ss',str(t0),'-t',str(float(sys.argv[3])-t0)] if len(sys.argv)>3 else []
w='/tmp/_dokum.wav'; subprocess.run(['ffmpeg','-v','error','-y',*ek,'-i',v,'-vn','-ac','1','-ar','16000',w],check=True)
r=subprocess.run(['ffmpeg','-nostats','-i',w,'-af','silencedetect=noise=-33dB:d=0.2','-f','null','-'],capture_output=True,text=True).stderr
s=[float(x) for x in re.findall(r'silence_start: ([\d.]+)',r)]; e=[float(x) for x in re.findall(r'silence_end: ([\d.]+)',r)]
a,sr=sf.read(w,dtype='float32'); T=len(a)/sr; k=[0]+[(x+y)/2 for x,y in zip(s,e)]+[T]; B=[]; b=0
for c in k[1:]:
    while c-b>14: B.append((b,b+12)); b+=12
    if c-b>=1.8 or c==T: B.append((b,c)); b=c
R=sherpa_onnx.OfflineRecognizer.from_whisper(encoder=str(M/'small-encoder.int8.onnx'),decoder=str(M/'small-decoder.int8.onnx'),tokens=str(M/'small-tokens.txt'),language='tr',task='transcribe',num_threads=2)
for x,y in B:
    if y-x<.4: continue
    st=R.create_stream(); st.accept_waveform(sr,a[int(x*sr):int(y*sr)]); R.decode_stream(st); print(f'{t0+x:7.2f}-{t0+y:7.2f} {st.result.text.strip()}')
print('sessizlikler:',' '.join(f'{t0+x:.2f}-{t0+y:.2f}' for x,y in zip(s,e)))
