"""Projekt-eigenen Themenkatalog ohne zusätzliche Abhängigkeiten lesbar ausgeben."""
from pathlib import Path
import html,re
ROOT=Path(__file__).resolve().parents[1]

def inline(text):
    text=html.escape(text)
    text=re.sub(r'`([^`]+)`',r'<code>\1</code>',text)
    return re.sub(r'\[([^\]]+)\]\((https?://[^ )]+)\)',r'<a href="\2" target="_blank" rel="noreferrer">\1 ↗</a>',text)

def main():
    lines=(ROOT/'docs/THEMENKATALOG.md').read_text(encoding='utf-8').splitlines()
    output=[];table=False;ordered=False
    for line in lines+['']:
        if line.startswith('|'):
            cells=[cell.strip() for cell in line.strip('|').split('|')]
            if all(re.fullmatch(r'[-: ]+',cell) for cell in cells):continue
            tag='td' if table else 'th'
            if not table:output.append('<div class="table-wrap"><table>');table=True
            output.append('<tr>'+''.join(f'<{tag}>{inline(cell)}</{tag}>' for cell in cells)+'</tr>');continue
        if table:output.append('</table></div>');table=False
        match=re.match(r'^\d+\. (.*)',line)
        if match:
            if not ordered:output.append('<ol>');ordered=True
            output.append(f'<li>{inline(match[1])}</li>');continue
        if ordered:output.append('</ol>');ordered=False
        if line.startswith('#'):
            level=len(line)-len(line.lstrip('#'));output.append(f'<h{level}>{inline(line[level:].strip())}</h{level}>')
        elif line.strip():output.append(f'<p>{inline(line)}</p>')
    document='''<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Themenkatalog · Deutschland Atlas</title><style>
    *{box-sizing:border-box}body{margin:0;background:#f5f3ed;color:#17263d;font:16px/1.6 system-ui,sans-serif}main{max-width:1120px;margin:32px auto;padding:24px}h1{font-size:clamp(28px,5vw,44px);line-height:1.2}h2{margin-top:48px}a{color:#123e84;text-underline-offset:3px}.table-wrap{overflow:auto;background:white;border:1px solid #d5dae2;border-radius:8px}table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;padding:12px 16px;border-bottom:1px solid #d5dae2;vertical-align:top}th{background:#e8edf5}code{font-size:13px;overflow-wrap:anywhere}li{margin:8px 0}a:focus-visible{outline:3px solid #123e84;outline-offset:3px}</style><main><a href="/">← Zum Deutschland Atlas</a>'''+''.join(output)+'</main></html>'
    (ROOT/'web/themen.html').write_text(document,encoding='utf-8')

if __name__=='__main__':main()
