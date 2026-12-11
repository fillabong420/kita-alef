import re
# Convert pointed Hebrew (nikud) to full unpointed spelling (ktiv male), the way people normally write.
POINTS='ְ-ׇּֿׁׂ'
HOLAM='ֹ';HOLAM_V='ֺ';KUBUTZ='ֻ';DAGESH='ּ';HIRIQ='ִ';SHVA='ְ'
VOWELS='ֱ-ָׇ'   # vowels other than shva/hiriq/holam/kubutz handled below
def plain(t):
  out=[];i=0;n=len(t)
  # split into letters with their point clusters
  units=[];
  for ch in t:
    if 'ְ'<=ch<='ׇ' or ch=='ֿ':
      if units: units[-1][1]+=ch
    else: units.append([ch,''])
  for k,(c,p) in enumerate(units):
    nxt=units[k+1] if k+1<len(units) else None
    is_heb='א'<=c<='ת'
    if not is_heb: out.append(c);continue
    word_start = k==0 or not ('א'<=units[k-1][0]<='ת')
    word_end = nxt is None or not ('א'<=nxt[0]<='ת')
    if c=='ו':
      # consonant vav inside a word (has a vowel other than holam/shuruk) is written double
      if not word_start and not word_end and p and HOLAM not in p and HOLAM_V not in p and p!=DAGESH and re.search('[ְ-ָׇ]',p.replace(DAGESH,'')):
        out.append('וו');continue
      out.append('ו');continue
    if c=='י':
      if not word_start and not word_end and DAGESH not in p and re.search('[ֱ-ָׇ]',p) and (units[k-1][0]!='י'):
        out.append('יי');continue
      out.append('י')
      if HOLAM in p and not (nxt and nxt[0]=='ו'): out.append('ו')
      continue
    out.append(c)
    if HIRIQ in p and nxt and '\u05D0'<=nxt[0]<='\u05EA' and nxt[0]!='י' and (DAGESH in nxt[1] or re.search('[\u05B1-\u05BB\u05C7]',nxt[1])) and not (nxt[0]=='ו' and (HOLAM in nxt[1] or nxt[1]==DAGESH)):
      out.append('י')
    if KUBUTZ in p: out.append('ו')
    elif HOLAM in p and not (nxt and nxt[0] in 'וא') and c!='ו':
      # holam written on the letter (holam haser): add vav; final "ה" with holam stays (e.g. איפֹה)
      if not (c=='פ' and nxt and nxt[0]=='ה' and word_end is False and (k+2>=len(units) or not ('א'<=units[k+2][0]<='ת'))):
        out.append('ו')
  return ''.join(out)
if __name__=='__main__':
  for w in ['עִגּוּל','רִבּוּעַ','מִלָּה','קִפּוֹד','צִפּוֹר','סִפְרוּ','נִסְפֹּר','מִסְפָּר','נִלְמַד','לִשְׁתַּיִם','אִמָּא','מַתְחִילָה','מְצֻיָּן!','יֹפִי!','הַמְּשֻׁלָּשׁ','הַכָּחֹל','יָרֹק','צָהֹב','נִסְפֹּר','שָׁוֶה','טַוָּס','אֵיפֹה','כׇּל הַכָּבוֹד!','שָׁלוֹם!','כָּכָה','גִ\'ירָפָה','בֵּית','מָה בָּא בַּהֶמְשֵׁךְ?','פָּחוֹת','דֹּב','תֻּכִּי','בּוֹאוּ נוֹרִיד','פּוֹעֶלֶת','אֲנִי מְדַבֶּרֶת','סִפְרוּ אֶת הָעִגּוּלִים הָרֵיקִים','לוֹחֲצִים','חֹם','קָטָן']:
    print(w,'→',plain(w))
