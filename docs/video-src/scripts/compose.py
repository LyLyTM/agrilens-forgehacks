import json,subprocess,os,concurrent.futures
root=os.path.expanduser('~/workspace/video-demo-v2'); outdir=os.path.expanduser('~/workspace/your_files/video-demo-hackathon-v2')
timings=json.load(open(f'{root}/src/timings.json')); os.makedirs(f'{root}/segments',exist_ok=True); os.makedirs(outdir,exist_ok=True)
names={'creditclock':'CreditClock','agrilens':'AgriLens','campusdoc':'CampusDoc'}
def seg(args):
 proj,lang,i,dur=args; out=f'{root}/segments/{proj}-{lang}-{i:02d}.mp4'
 if os.path.exists(out): return out
 vf=f"scale=2048:1152,crop=1920:1080:x='64+10*sin(t/3.1)':y='36+8*cos(t/4.3)',fade=t=in:st=0:d=0.45,fade=t=out:st={dur-0.45:.2f}:d=0.45,format=yuv420p"
 subprocess.run(['ffmpeg','-v','error','-y','-loop','1','-t',str(dur),'-i',f'{root}/stills/{proj}-{lang}-{i:02d}.png','-i',f'{root}/audio/{proj}-{i:02d}-{lang}.mp3','-filter_complex',f'[0:v]{vf}[v];[1:a]apad,atrim=0:{dur},aresample=48000[a]','-map','[v]','-map','[a]','-r','24','-c:v','libx264','-preset','ultrafast','-crf','19','-c:a','aac','-b:a','160k',out],check=True)
 return out
jobs=[(p,l,i,d) for p,ds in timings.items() for l in ('en','vi') for i,d in enumerate(ds)]
with concurrent.futures.ThreadPoolExecutor(3) as ex: list(ex.map(seg,jobs))
for proj,ds in timings.items():
 for lang in ('en','vi'):
  lst=f'{root}/segments/{proj}-{lang}.txt'
  open(lst,'w').write(''.join(f"file '{root}/segments/{proj}-{lang}-{i:02d}.mp4'\n" for i in range(len(ds))))
  total=sum(ds); out=f'{outdir}/{names[proj]}-demo-{lang.upper()}-v2.mp4'
  subprocess.run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',lst,'-i',f'{root}/public/music.wav','-filter_complex',f'[1:a]atrim=0:{total},volume=0.5[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]','-map','0:v','-map','[a]','-c:v','copy','-c:a','aac','-b:a','192k','-movflags','+faststart',out],check=True)
  print(out,round(total,1))
