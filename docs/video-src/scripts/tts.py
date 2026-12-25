import json, subprocess, os, concurrent.futures
root=os.path.expanduser('~/workspace/video-demo-v2')
data=json.load(open(f'{root}/src/scenes.json'))
os.makedirs(f'{root}/audio',exist_ok=True)
jobs=[]
for proj,p in data.items():
  for i,s in enumerate(p['scenes']):
    for lang,voice in [('en','en-US-AriaNeural'),('vi','vi-VN-HoaiMyNeural')]:
      out=f'{root}/audio/{proj}-{i:02d}-{lang}.mp3'
      jobs.append((out,voice,s[lang]))
def run(j):
  out,voice,text=j
  if not os.path.exists(out) or os.path.getsize(out)<1000:
    import time
    for a in range(6):
      r=subprocess.run([f'{root}/.venv/bin/edge-tts','--voice',voice,'--rate=-4%','--text',text,'--write-media',out],capture_output=True)
      if r.returncode==0 and os.path.getsize(out)>1000: break
      time.sleep(3+a*3)
    else: raise RuntimeError(out)
  d=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',out]))
  return out,d
with concurrent.futures.ThreadPoolExecutor(3) as ex:
  res=dict(ex.map(run,jobs))
timings={}
for proj,p in data.items():
  ds=[]
  for i,s in enumerate(p['scenes']):
    en=res[f'{root}/audio/{proj}-{i:02d}-en.mp3']; vi=res[f'{root}/audio/{proj}-{i:02d}-vi.mp3']
    ds.append(round(max(en,vi)+1.1,2)); print(proj,i,round(en,1),round(vi,1),'scene',ds[-1])
  timings[proj]=ds; print(proj,'TOTAL',round(sum(ds),1))
json.dump(timings,open(f'{root}/src/timings.json','w'),indent=1)
