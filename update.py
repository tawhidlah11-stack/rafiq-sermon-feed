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
def fetch(url,limit):
    with urllib.request.urlopen(url,timeout=30) as r:
        if urllib.parse.urlparse(r.url).hostname not in ('habous.gov.ma','www.habous.gov.ma'): raise ValueError('Unexpected host')
        data=r.read(limit+1)
        if len(data)>limit: raise ValueError('Too large')
        return data
if __name__=='__main__':
    item=extract(fetch(SITE,4000000).decode('utf-8'))
    path=pathlib.Path('sermon.json')
    if path.exists() and json.loads(path.read_text())['date']>item['date']: raise ValueError('Older sermon')
    if not fetch(item['url'],24000000).startswith(b'%PDF-'): raise ValueError('Invalid PDF')
    path.write_text(json.dumps(item,ensure_ascii=False)+'\n',encoding='utf-8')
