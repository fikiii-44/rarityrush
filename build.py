from pathlib import Path
import json
p=Path(__file__).parent
themes=json.loads((p/'themes.json').read_text(encoding='utf-8'))
public=[{k:t[k] for k in ('id','name','name_sr','icon','locale') if k in t} for t in themes]
(p/'index.html').write_text((p/'template.html').read_text(encoding='utf-8').replace('/*THEMES*/[]',json.dumps(public,ensure_ascii=False,separators=(',',':'))),encoding='utf-8')
print('Built public HTML (category metadata only)')
