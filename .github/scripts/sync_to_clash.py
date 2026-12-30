import ipaddress
import re
from sync_guard import sync

RULE_PREFIXES = (
    'DOMAIN,',
    'DOMAIN-SUFFIX,',
    'DOMAIN-KEYWORD,',
    'IP-CIDR,',
    'IP-CIDR6,',
    'IP-ASN,',
    'PROCESS-NAME,',
    'AND,',
)

CN_PUNCT = str.maketrans('，。、；：', ',.,;:')

def has_chinese(s: str) -> bool:
    return bool(re.search(r'[\u4e00-\u9fff]', s))

def udp_port_rule(line, *, clash):
    match = re.fullmatch(r'AND,\(\((?:PROTOCOL|NETWORK),UDP\),\(DE?ST-PORT,(\d+-\d+)\)\)', line, re.I)
    if not match:
        return line
    proto, port = ('NETWORK', 'DST-PORT') if clash else ('PROTOCOL', 'DEST-PORT')
    return f'AND,(({proto},UDP),({port},{match.group(1)}))'


def normalize(line: str):
    line = line.strip()
    if not line.startswith('#'):
        line = line.translate(CN_PUNCT)
    if not line:
        return None
    # 注释行原样保留
    if line.startswith('#'):
        return line
    if line in {'rules:', 'payload:'}:
        return None
    if line.startswith('- '):
        line = line[2:].strip()
    if line.startswith('#') or re.match(r'^(?:PROCESS-NAME|DOMAIN-SUFFIX),\s*#', line):
        return None
    if ' #' in line:
        line = line.split(' #', 1)[0].strip()
    if not line:
        return None
    # 已有合法前缀，原样保留
    if line.startswith(RULE_PREFIXES):
        return line

    # Windows 可执行文件名也含有点号，先于域名判断。
    if line.lower().endswith('.exe'):
        return f'PROCESS-NAME,{line}'

    # 含中文且无合法前缀，原样保留，不加前缀
    if has_chinese(line):
        return line

    m = re.fullmatch(r'([^,/]+)(?:/([0-9]{1,2}))?(?:,(no-resolve))?', line, re.IGNORECASE)
    if m:
        raw_ip = m.group(1)
        mask = m.group(2)
        extra = f',{m.group(3)}' if m.group(3) else ''
        try:
            ipaddress.IPv4Address(raw_ip)
            return f'IP-CIDR,{raw_ip}/{mask or "32"}{extra}'
        except ValueError:
            pass

    if '.' in line:
        return f'DOMAIN-SUFFIX,{line}'

    return f'PROCESS-NAME,{line}'

if __name__ == '__main__':
    sync('Surge', normalize, udp_port_rule)
