import json, re, datetime, urllib.request, urllib.parse, pathlib
from html.parser import HTMLParser
SITE='https://www.habous.gov.ma/'
class Parser(HTMLParser):
    def __init__(self):
        super().__init__(); self.links=[]; self.heading=False; self.title=''
    def handle_starttag(self, tag, attrs):
        if tag=='h3': self.heading=True; self.title=''
        if tag=='a':
            url=urllib.parse.urljoin(SITE,dict(attrs).get('href',''))
            m=re.fullmatch(r'https://(?:www\.)?habous\.gov\.ma/assets/docs/khotba-(\d{4}-\d{2}-\d{2})\.pdf',url)
            if m: self.links.append((m[1],self.title.strip().strip('"'),url))
    def handle_endtag(self,tag):
        if tag=='h3': self.heading=False
    def handle_data(self,data):
        if self.heading: self.title+=data

def extract(html):
    p=Parser(); p.feed(html); candidates=[]
    for date,title,url in p.links:
        d=datetime.date.fromisoformat(date)
        if d.weekday()==4 and title: candidates.append(dict(date=date,title=title,url=url))
    if not candidates: raise ValueError('No recognized sermon')
    return max(candidates,key=lambda x:x['date'])
def https_official(url):
    u=urllib.parse.urlparse(url)
    hosts=('habous.gov.ma','www.habous.gov.ma','cso.ma','www.cso.ma')
    if u.hostname not in hosts or u.username or u.password or u.port is not None or u.scheme not in ('http','https'):
        raise ValueError('Unexpected origin')
    host='www.habous.gov.ma' if u.hostname=='habous.gov.ma' else u.netloc
    return urllib.parse.urlunparse(u._replace(scheme='https',netloc=host))

def fetch(url,limit):
    req=urllib.request.Request(https_official(url),headers={'User-Agent':'RafiqImam/4.2 (Android)'})
    with urllib.request.urlopen(req,timeout=30) as r:
        if urllib.parse.urlparse(r.url).scheme!='https': raise ValueError('Insecure redirect')
        if urllib.parse.urlparse(r.url).hostname not in ('habous.gov.ma','www.habous.gov.ma','cso.ma','www.cso.ma'): raise ValueError('Unexpected host')
        data=r.read(limit+1)
        if len(data)>limit: raise ValueError('Too large')
        return data

COUNCIL='https://cso.ma/?page_id=13270'
MONTHS={'يناير':1,'فبراير':2,'مارس':3,'أبريل':4,'ابريل':4,'ماي':5,'يونيو':6,'يوليوز':7,'غشت':8,'شتنبر':9,'أكتوبر':10,'اكتوبر':10,'نونبر':11,'دجنبر':12}
class Links(HTMLParser):
    def __init__(self,base):
        super().__init__(); self.base=base; self.links=[]; self.current=None
    def handle_starttag(self,tag,attrs):
        if tag=='a': self.current=[urllib.parse.urljoin(self.base,dict(attrs).get('href','')),'']
    def handle_data(self,data):
        if self.current: self.current[1]+=data
    def handle_endtag(self,tag):
        if tag=='a' and self.current:
            self.links.append(self.current); self.current=None
def links(url):
    p=Links(url); p.feed(fetch(url,4000000).decode('utf-8')); return p.links
def council():
    candidates=[]
    for url,title in links(COUNCIL):
        title=' '.join(title.split())
        if 'خطبة منبرية' not in title or urllib.parse.urlparse(url).hostname not in ('cso.ma','www.cso.ma'): continue
        m=re.search(r'(\d{1,2})\s*('+'|'.join(MONTHS)+r')\s*(\d{4})',title)
        if not m: continue
        d=datetime.date(int(m[3]),MONTHS[m[2]],int(m[1]))
        if d.weekday()!=4: continue
        candidates.append((d,title,url))
    for d,title,page in sorted(set(candidates),reverse=True)[:3]:
        if d < datetime.date.today()-datetime.timedelta(days=7): continue
        for url,label in sorted(links(page),key=lambda x:'صغيرة' not in x[1]):
            if 'رابط الخطبة' not in label: continue
            if urllib.parse.urlparse(url).hostname not in ('cso.ma','www.cso.ma'): continue
            if fetch(url,24000000).startswith(b'%PDF-'):
                return dict(date=d.isoformat(),title=title,url=https_official(url),source='cso.ma')
    raise ValueError('No recent verified council PDF')
def ministry():
    item=extract(fetch(SITE,4000000).decode('utf-8'))
    if not fetch(item['url'],24000000).startswith(b'%PDF-'): raise ValueError('Invalid PDF')
    item['source']='habous.gov.ma'
    return item
if __name__=='__main__':
    path=pathlib.Path('sermon.json')
    old=json.loads(path.read_text()) if path.exists() else None
    for source in (council,ministry):
        try:
            item=source()
            d=datetime.date.fromisoformat(item['date'])
            today=datetime.date.today()
            if not today-datetime.timedelta(days=7)<=d<=today+datetime.timedelta(days=7): raise ValueError('Date outside current week')
            if old and old['date']>item['date']: raise ValueError('Older sermon')
            path.write_text(json.dumps(item,ensure_ascii=False)+'\n',encoding='utf-8')
            print('Verified sermon:',item['date'],item['source'])
            break
        except Exception as e:
            print(source.__name__,type(e).__name__,str(e))
    else:
        raise SystemExit('No verified current sermon; previous feed preserved')
