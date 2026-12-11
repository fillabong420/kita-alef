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
print('total',len(jobs),flush=True)
# ---- pronunciation fixes (chosen by ear, see the listening pages) ----
import re,hashlib,subprocess,tempfile,sys
sys.path.insert(0,HERE);from plainheb import plain
HEB='\u05B0-\u05EA'
# Hebrew is sent without nikud, in full spelling: Chirp reads that far better than pointed text.
# Letter names keep their nikud (otherwise בית reads as "bayit"); דלת is sent in Latin letters.
LETTERS=['אָלֶף','בֵּית','גִּימֶל','דָּלֶת','הֵא','וָו','זַיִן','חֵית','טֵית','יוֹד','כַּף','לָמֶד','מֵם','נוּן','סָמֶךְ','עַיִן','פֵּא','צָדִי','קוֹף','רֵישׁ','שִׁין','תָּו']
# how each letter name is sent (chosen by ear); names not listed keep their nikud
LETTER_SAY={'אָלֶף':'alef','בֵּית':'bet','גִּימֶל':'gimmel','דָּלֶת':'dalet','הֵא':'hey','וָו':'vav','זַיִן':'zayin','חֵית':'khet','טֵית':'tet','יוֹד':'yod',
  'כַּף':'כף','לָמֶד':'LAmed','מֵם':'מֵם','נוּן':'נוּן','סָמֶךְ':'samekh','עַיִן':'ayin','פֵּא':'pey','צָדִי':'tsadi','קוֹף':'koof','רֵישׁ':'reysh','שִׁין':'shin','תָּו':'tav'}
UNTESTED={'hey','vav','zayin','tet','yod','ayin','pey','tav'}
KEEP_WORDS={'תֻּכִּי':'תוּכִּי'}   # words that read better with nikud
# example words that need a different spelling, per voice (chosen by ear)
WORD_SAY={'Leda':{'גָּמָל':'gamal','טַוָּס':'tavas','פִּיל':'פִּיל','נָמֵר':'נָמֵר'},'Puck':{'גָּמָל':'gamal','טַוָּס':'tavas'}}
FIX={'אפס':'0','לאפס':'ל-0','עשר':'10','לעשר':'ל-10','עשרים':'עסרים','לעשרים':'לעסרים'}
TRIM={'אֶפֶס':'המספר, 0.','אֶפֶס?':'המספר, 0?'}   # said on their own: record with context, then cut the context off
def respell(t,l,V):
  if l!='he': return t
  if t in TRIM: return TRIM[t]
  keep={}
  def protect(m,WS=None):
    WS=WORD_SAY.get(V,{})
    k=f'\uE000{len(keep)}\uE001';keep[k]=WS.get(m.group(0)) or LETTER_SAY.get(m.group(0)) or KEEP_WORDS.get(m.group(0),m.group(0));return k
  WS=WORD_SAY.get(V,{})
  for w in sorted(LETTERS+list(KEEP_WORDS)+list(WS),key=len,reverse=True):
    t=re.sub(f'(?<![{HEB}]){re.escape(w)}(?![{HEB}])',protect,t)
  t=plain(t)
  for w in sorted(FIX,key=len,reverse=True):
    t=re.sub(f'(?<![{HEB}]){re.escape(w)}(?![{HEB}])',FIX[w],t)
  for k,v in keep.items(): t=t.replace(k,v)
  return t
SENT_F=os.path.join(OUT,'..','tools','sent.json')
SENT=json.load(open(SENT_F)) if os.path.exists(SENT_F) else {}
h=lambda x:hashlib.sha1(x.encode()).hexdigest()[:12]
if not SENT:  # first run with this file: clips whose text needs no fix are already right
  for V0,t0,l0,k0 in jobs:
    if os.path.exists(f'{OUT}/{V0}/{k0}.mp3') and respell(t0,l0,V0)==t0: SENT[V0+'/'+k0]=h(t0)
PINNED=json.load(open(os.path.join(OUT,'..','tools','pinned.json'))) if os.path.exists(os.path.join(OUT,'..','tools','pinned.json')) else {}
# clips picked by ear (tools/pinned.json) are never re-recorded
todo=[j for j in jobs if (j[0]+'/'+j[3]) not in PINNED and ( not os.path.exists(f'{OUT}/{j[0]}/{j[3]}.mp3') or SENT.get(j[0]+'/'+j[3])!=h(respell(j[1],j[2],j[0])))]
print('after pronunciation fixes, to make',len(todo),'chars',sum(len(respell(j[1],j[2],j[0])) for j in todo),flush=True)
def cut_context(wav,mp3):
  out=subprocess.run(['ffmpeg','-hide_banner','-i',wav,'-af','silencedetect=noise=-35dB:d=0.05','-f','null','-'],capture_output=True,text=True).stderr
  st=[float(x) for x in re.findall(r'silence_start: ([\d.]+)',out)];en=[float(x) for x in re.findall(r'silence_end: ([\d.]+)',out)]
  g=[(a,b) for a,b in zip(st,en) if a>0.45 and b-a>=0.15]
  if not g: raise RuntimeError('no pause to cut at')
  subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-ss',str(g[0][1]-0.03),'-i',wav,'-af','afade=t=in:d=0.015,silenceremove=stop_periods=-1:stop_duration=0.2:stop_threshold=-45dB','-ar','24000','-b:a','64k',mp3],check=True)
lock=threading.Lock();done=[0];chars=[0];fails=[]
def synth(j):
  V,t0,l,k=j;lang='he-IL' if l=='he' else 'en-US';t=respell(t0,l,V);trim=l=='he' and t0 in TRIM
  body=json.dumps({"input":{"text":t},"voice":{"languageCode":lang,"name":f"{lang}-Chirp3-HD-{V}"},"audioConfig":{"audioEncoding":"LINEAR16" if trim else "MP3","sampleRateHertz":24000}}).encode()
  for attempt in range(8):
    try:
      r=urllib.request.Request("https://texttospeech.googleapis.com/v1/text:synthesize",data=body,headers={"Content-Type":"application/json","X-Goog-Api-Key":KEY})
      a=base64.b64decode(json.load(urllib.request.urlopen(r,timeout=60))["audioContent"])
      if trim:
        w=tempfile.mktemp(suffix='.wav');open(w,'wb').write(a);cut_context(w,f'{OUT}/{V}/{k}.mp3');os.remove(w)
      else: open(f'{OUT}/{V}/{k}.mp3','wb').write(a)
      with lock: SENT[V+'/'+k]=h(t)
      with lock:
        done[0]+=1;chars[0]+=len(t)
        if done[0]%250==0:
          print(done[0],'done',chars[0],'chars',flush=True);json.dump(SENT,open(SENT_F,'w'),ensure_ascii=False,indent=0)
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
    if f.endswith('.mp3') and (V,f[:-4]) not in used and f'{V}/{f[:-4]}' not in PINNED: os.remove(f'{OUT}/{V}/{f}')
keys=sorted({j[3] for j in jobs if os.path.exists(f'{OUT}/{j[0]}/{j[3]}.mp3')})
json.dump({"voices":VOICES,"keys":keys},open(f'{OUT}/index.json','w'))
json.dump(SENT,open(SENT_F,'w'),ensure_ascii=False,indent=0)
print('made',done[0],'chars',chars[0],'fails',len(fails));[print(f) for f in fails[:5]]
