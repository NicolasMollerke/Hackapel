"""Lista cenas ópticas (Sentinel-2, Landsat) e radar (Sentinel-1) sobre Pelotas no Planetary Computer (aberto, sem chave)."""
import json, time, requests, pandas as pd
from pathlib import Path
V2=Path(__file__).resolve().parents[1]; OUT=V2/'dados_brutos/satelite'
BBOX=[-52.45,-31.83,-52.15,-31.66]
def busca(cols,ini,fim,q=None):
    body=dict(collections=cols,bbox=BBOX,datetime=f"{ini}/{fim}",limit=250)
    if q: body['query']=q
    url="https://planetarycomputer.microsoft.com/api/stac/v1/search"; out=[]
    while True:
        for i in range(6):
            try: r=requests.post(url,json=body,timeout=90); r.raise_for_status(); break
            except requests.RequestException:
                if i==5: raise
                time.sleep(5*(i+1))
        j=r.json(); out+=j["features"]
        n=[l for l in j.get('links',[]) if l['rel']=='next']
        if not n: return out
        body=n[0]['body']; time.sleep(.3)
if __name__=='__main__':
    L=[]
    for a in range(2015,2027):
        for c,q in [('sentinel-2-l2a',{'eo:cloud_cover':{'lt':40}}),('landsat-c2-l2',{'eo:cloud_cover':{'lt':50}}),('sentinel-1-rtc',None)]:
            fs=busca([c],f'{a}-01-01',f'{a}-12-31',q); L+=fs; print(a,c,len(fs),flush=True)
    (OUT/'cenas.json').write_text(json.dumps(L))
