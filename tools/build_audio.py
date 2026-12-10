import asyncio,json,os,sys,time,base64,urllib.request,urllib.error,threading
from concurrent.futures import ThreadPoolExecutor
from playwright.async_api import async_playwright
KEY=os.environ['GOOGLE_TTS_KEY']  # never commit the key
HERE=os.path.dirname(os.path.abspath(__file__))
OUT=os.path.join(HERE,'..','audio')
VOICES=['Leda','Puck']
async def phrases():
  async with async_playwright() as p:
    b=await p.chromium.launch();pg=await b.new_page()
    await pg.goto('file://'+os.path.abspath(os.path.join(HERE,'..','index.html')));await pg.wait_for_timeout(300)
    r=await pg.evaluate("window.__rec.allPhrases().map(([t,l])=>({t,l,ids:Object.fromEntries(%s.map(V=>[V,window.__rec.clipId(V,t,l)]))}))"%json.dumps(VOICES))
    await b.close();return r
items=asyncio.run(phrases())
jobs=[]
for V in VOICES:
  os.makedirs(f'{OUT}/{V}',exist_ok=True)
  for it in items: jobs.append((V,it['t'],it['l'],it['ids'][V]))
todo=[j for j in jobs if not os.path.exists(f'{OUT}/{j[0]}/{j[3]}.mp3')]
print('total',len(jobs),'to make',len(todo),'chars',sum(len(j[1]) for j in todo),flush=True)
lock=threading.Lock();done=[0];chars=[0];fails=[]
def synth(j):
  V,t,l,k=j;lang='he-IL' if l=='he' else 'en-US'
  body=json.dumps({"input":{"text":t},"voice":{"languageCode":lang,"name":f"{lang}-Chirp3-HD-{V}"},"audioConfig":{"audioEncoding":"MP3","sampleRateHertz":24000}}).encode()
  for attempt in range(8):
    try:
      r=urllib.request.Request("https://texttospeech.googleapis.com/v1/text:synthesize",data=body,headers={"Content-Type":"application/json","X-Goog-Api-Key":KEY})
      a=base64.b64decode(json.load(urllib.request.urlopen(r,timeout=60))["audioContent"])
      open(f'{OUT}/{V}/{k}.mp3','wb').write(a)
      with lock:
        done[0]+=1;chars[0]+=len(t)
        if done[0]%250==0: print(done[0],'done',chars[0],'chars',flush=True)
      return
    except urllib.error.HTTPError as e:
      if e.code in (429,500,503): time.sleep(2**attempt);continue
      fails.append((j,e.code,e.read()[:200]));return
    except Exception as e:
      time.sleep(2**attempt)
  fails.append((j,'retries',''))
with ThreadPoolExecutor(8) as ex: list(ex.map(synth,todo))
# prune clips no longer used
used={(j[0],j[3]) for j in jobs}
for V in VOICES:
  for f in os.listdir(f'{OUT}/{V}'):
    if f.endswith('.mp3') and (V,f[:-4]) not in used: os.remove(f'{OUT}/{V}/{f}')
keys=sorted({j[3] for j in jobs if os.path.exists(f'{OUT}/{j[0]}/{j[3]}.mp3')})
json.dump({"voices":VOICES,"keys":keys},open(f'{OUT}/index.json','w'))
print('made',done[0],'chars',chars[0],'fails',len(fails));[print(f) for f in fails[:5]]
