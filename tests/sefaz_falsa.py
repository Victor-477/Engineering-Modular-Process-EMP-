"""Ensaio completo da NF-e contra uma SEFAZ de mentira, com TLS mútuo.

Sobe o EMP, emite, transmite, cancela, corrige e inutiliza, e confere do lado
de cá, com bibliotecas independentes, o que a SEFAZ conferiria: esquema XSD,
digest e assinatura, chave, somas. Não prova que a SEFAZ aceita as regras
fiscais cadastradas: isso só a homologação de verdade diz.

    pip install lxml cryptography
    python tests/sefaz_falsa.py <pyrovm> <emp.pyro> [pasta dos XSD PL_010]

Os XSD vêm do portal da NF-e (ou de nfephp-org/sped-nfe, schemes/PL_010*).
Precisa do openssl no PATH, para criar os certificados.
"""
import base64, hashlib, json, os, re, shutil, ssl, subprocess, sys, tempfile, threading, time
import urllib.error, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from lxml import etree

VM, EMP = map(os.path.abspath, sys.argv[1:3])
XSD = os.path.abspath(sys.argv[3]) if len(sys.argv) > 3 else None
NS = '{http://www.portalfiscal.inf.br/nfe}'
DS = '{http://www.w3.org/2000/09/xmldsig#}'
# CNPJ=12ABC34501DE35 no ambiente repete tudo com um CNPJ alfanumérico.
CNPJ = os.environ.get('CNPJ', '11222333000181')
falhas = 0
modo = {'v': 'normal'}
autorizadas, eventos, recibos, recebidas, cartas = {}, {}, {}, [], set()


def ok(nome, cond, detalhe=''):
    global falhas
    falhas += not cond
    print(('  ok    ' if cond else '  FALHA ') + nome + ('' if cond else f'  -> {str(detalhe)[:900]}'))


_esq = {}
def valida(raiz, xsd):
    if not XSD:
        return
    if xsd not in _esq:
        _esq[xsd] = etree.XMLSchema(etree.parse(os.path.join(XSD, xsd)))
    e = _esq[xsd]
    doc = etree.fromstring(etree.tostring(raiz))
    ok(f'XSD {xsd}', e.validate(doc), e.error_log)


def c14n(e):
    # Relido como documento: no lxml, canonizar um subelemento de namespace
    # herdado solta xmlns="" nos filhos.
    return etree.tostring(etree.fromstring(etree.tostring(e, with_tail=False)), method='c14n')


def confere_assinatura(pai, nome):
    """Recalcula digest e RSA a partir do que chegou pela rede."""
    inf, sig = pai.find(NS + nome), pai.find(DS + 'Signature')
    dig = base64.b64encode(hashlib.sha1(c14n(inf)).digest()).decode()
    si = sig.find(DS + 'SignedInfo')
    cert = x509.load_der_x509_certificate(base64.b64decode(sig.find(f'.//{DS}X509Certificate').text))
    certo = dig == si.find(f'.//{DS}DigestValue').text and si.find(DS + 'Reference').get('URI') == '#' + inf.get('Id')
    try:
        cert.public_key().verify(base64.b64decode(sig.find(DS + 'SignatureValue').text),
                                 c14n(si), padding.PKCS1v15(), hashes.SHA1())
    except Exception as e:
        certo = False
    ok(f'assinatura de {nome}', certo, (dig, si.find(f'.//{DS}DigestValue').text))
    return dig


def tag(x, n):
    e = x.find(f'.//{NS}{n}')
    return e.text if e is not None else None


def prot(ch, c='100', motivo='Autorizado o uso da NF-e'):
    return (f'<protNFe versao="4.00"><infProt><tpAmb>2</tpAmb><verAplic>T1</verAplic><chNFe>{ch}</chNFe><dhRecbto>2026-12-26T12:00:00-03:00</dhRecbto>'
            + (f'<nProt>{autorizadas[ch][0]}</nProt><digVal>{autorizadas[ch][1]}</digVal>' if c == '100' else '')
            + f'<cStat>{c}</cStat><xMotivo>{motivo}</xMotivo></infProt></protNFe>')


def ret(nome, corpo, versao='4.00'):
    return f'<{nome} xmlns="{NS[1:-1]}" versao="{versao}"><tpAmb>2</tpAmb><verAplic>T1</verAplic>{corpo}</{nome}>'


class Sefaz(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_POST(self):
        bruto = self.rfile.read(int(self.headers['Content-Length']))
        serv = self.path.strip('/')
        env = etree.fromstring(bruto)
        dados = env.find('.//{*}nfeDadosMsg')
        ok(f'{serv}: envelope', 'application/soap+xml' in self.headers['Content-Type'] and dados is not None
           and self.headers['Content-Type'].split('"')[1].startswith(dados.tag.split('}')[0][1:] + '/'), self.headers['Content-Type'])
        ok(f'{serv}: certificado do cliente', CNPJ in str(self.connection.getpeercert()['subject']))
        m = modo['v']
        # Recortada do envelope, como a SEFAZ faz: dentro dele o C14N herdaria
        # os namespaces do SOAP e nenhuma assinatura conferiria.
        msg = etree.fromstring(re.search(rb'<nfeDadosMsg[^>]*>(.*)</nfeDadosMsg>', bruto, re.S)[1])
        r = getattr(self, serv)(msg, m)
        if r is None:           # recebeu, processou e a linha caiu
            self.close_connection = True
            self.connection.close()
            return
        r = ('<?xml version="1.0" encoding="UTF-8"?><soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope"><soap:Body>'
             f'<nfeResultMsg xmlns="{dados.tag.split("}")[0][1:]}">{r}</nfeResultMsg></soap:Body></soap:Envelope>').encode()
        self.send_response(200); self.send_header('Content-Length', str(len(r))); self.end_headers(); self.wfile.write(r)

    def status(self, x, m):
        valida(x, 'consStatServ_v4.00.xsd')
        return ret('retConsStatServ', '<cStat>107</cStat><xMotivo>Servico em Operacao</xMotivo>')

    def autorizar(self, x, m):
        valida(x, 'enviNFe_v4.00.xsd')
        nfe = x.find(NS + 'NFe'); inf = nfe[0]; ch = inf.get('Id')[3:]
        dig = confere_assinatura(nfe, 'infNFe')
        recebidas.append(etree.tostring(nfe))
        confere_somas(inf)
        if m == 'lento': time.sleep(3)
        if m == 'parado':
            return ret('retEnviNFe', '<cStat>108</cStat><xMotivo>Servico Paralisado Momentaneamente</xMotivo>')
        c, mot = '100', 'Autorizado o uso da NF-e'
        if ch in autorizadas: c, mot = '204', 'Rejeicao: Duplicidade de NF-e'
        elif m == 'rejeita': c, mot = '778', 'Rejeicao: Informado NCM inexistente'
        else: autorizadas[ch] = ['1352600000%05d' % len(autorizadas), dig]
        if m == 'cai': return None
        if m == 'recibo':
            recibos['351000000000001'] = [ch, 0]
            return ret('retEnviNFe', '<cStat>103</cStat><xMotivo>Lote recebido com sucesso</xMotivo><cUF>35</cUF><dhRecbto>2026-12-26T12:00:00-03:00</dhRecbto><infRec><nRec>351000000000001</nRec><tMed>1</tMed></infRec>')
        return ret('retEnviNFe', '<cStat>104</cStat><xMotivo>Lote processado</xMotivo>' + prot(ch, c, mot))

    def recibo(self, x, m):
        valida(x, 'consReciNFe_v4.00.xsd')
        r = recibos[tag(x, 'nRec')]; r[1] += 1
        if r[1] == 1: return ret('retConsReciNFe', '<cStat>105</cStat><xMotivo>Lote em processamento</xMotivo>')
        return ret('retConsReciNFe', '<cStat>104</cStat><xMotivo>Lote processado</xMotivo>' + prot(r[0]))

    def consultar(self, x, m):
        valida(x, 'consSitNFe_v4.00.xsd')
        ch = tag(x, 'chNFe')
        if ch not in autorizadas: return ret('retConsSitNFe', '<cStat>217</cStat><xMotivo>Rejeicao: NF-e nao consta na base</xMotivo>')
        ev = eventos.get(ch, '')
        return ret('retConsSitNFe', ('<cStat>101</cStat><xMotivo>Cancelamento homologado</xMotivo>' if ev else '<cStat>100</cStat><xMotivo>Autorizado</xMotivo>') + prot(ch) + ev)

    def evento(self, x, m):
        tp = tag(x, 'tpEvento')
        if CNPJ.isdigit():
            valida(x, 'envEventoCancNFe_v1.00.xsd' if tp == '110111' else 'envCCe_v1.00.xsd')
        else:   # no PL_010i só o leiaute genérico de eventos já aceita letras no Id
            ok('Id do evento', re.fullmatch('ID[0-9]{12}[0-9A-Z]{12}[0-9]{28}', x.find(f'.//{NS}infEvento').get('Id')))
        ev = x.find(NS + 'evento'); confere_assinatura(ev, 'infEvento')
        ch = tag(x, 'chNFe'); c = '135'
        if tp == '110111' and ch in eventos: c = '573'
        seq = (ch, tag(x, 'nSeqEvento'))
        if tp == '110110':
            c = '573' if seq in cartas else '135'; cartas.add(seq)
        r = (f'<retEvento xmlns="{NS[1:-1]}" versao="1.00"><infEvento><tpAmb>2</tpAmb><verAplic>T</verAplic><cOrgao>35</cOrgao><cStat>{c}</cStat><xMotivo>{"Evento registrado" if c == "135" else "Rejeicao: Duplicidade de evento"}</xMotivo>'
             f'<chNFe>{ch}</chNFe><tpEvento>{tp}</tpEvento><nProt>135260000099999</nProt></infEvento></retEvento>')
        if tp == '110111' and c == '135':
            eventos[ch] = '<procEventoNFe versao="1.00">' + etree.tostring(ev).decode() + r + '</procEventoNFe>'
        if m == 'cai': return None
        return ret('retEnvEvento', f'<idLote>1</idLote><cOrgao>35</cOrgao><cStat>128</cStat><xMotivo>Lote de Evento Processado</xMotivo>{r}', '1.00')

    def inutilizar(self, x, m):
        valida(x, 'inutNFe_v4.00.xsd'); confere_assinatura(x, 'infInut')
        return f'<retInutNFe xmlns="{NS[1:-1]}" versao="4.00"><infInut><tpAmb>2</tpAmb><verAplic>T</verAplic><cStat>102</cStat><xMotivo>Inutilizacao de numero homologado</xMotivo><cUF>35</cUF><nProt>135260000088888</nProt></infInut></retInutNFe>'


def confere_somas(inf):
    """As contas que a SEFAZ refaz: itens somam os totais, total fecha."""
    c = lambda e, p: sum(round(float(v.text) * 100) for v in e.iterfind('.//' + '/'.join(NS + q for q in p.split('/'))))
    t = inf.find(NS + 'total/' + NS + 'ICMSTot')
    ruim = []
    for tot, item in {'vProd': 'prod/vProd', 'vFrete': 'prod/vFrete', 'vDesc': 'prod/vDesc', 'vOutro': 'prod/vOutro', 'vIPI': 'IPITrib/vIPI', 'vPIS': 'PIS//vPIS', 'vCOFINS': 'COFINS//vCOFINS', 'vICMS': 'ICMS//vICMS', 'vST': 'ICMS//vICMSST', 'vBC': 'ICMS//vBC'}.items():
        s = 0
        for d in inf.iterfind(NS + 'det'):
            s += sum(round(float(v.text) * 100) for v in d.iterfind('.//' + '/'.join(NS + q if q else q for q in item.split('/'))))
        if s != c(t, tot): ruim.append((tot, c(t, tot), s))
    for d in inf.iterfind(NS + 'det'):
        p = d.find(NS + 'prod'); g = lambda n: float(p.find(NS + n).text)
        if abs(g('qCom') * g('vUnCom') - g('vProd')) > 0.0051: ruim.append(('vProd', g('qCom') * g('vUnCom'), g('vProd')))
        for base, aliq, v in (('vBC', 'pICMS', 'vICMS'), ('vBCST', 'pICMSST', None), ('vBC', 'pIPI', 'vIPI'), ('vBC', 'pPIS', 'vPIS'), ('vBC', 'pCOFINS', 'vCOFINS'), ('vBC', 'pCBS', 'vCBS')):
            a = d.find(f'.//{NS}{aliq}')
            if a is None or v is None: continue
            grupo = a.getparent() if aliq != 'pCBS' else a.getparent().getparent()
            if d.find(f'.//{NS}gRed') is not None and aliq == 'pCBS': continue
            b, val = float(grupo.find(NS + base).text), float(a.getparent().find(NS + v).text)
            if abs(b * float(a.text) / 100 - val) > 0.0051: ruim.append((v, b, a.text, val))
    nota = c(t, 'vProd') - c(t, 'vDesc') + c(t, 'vST') + c(t, 'vFrete') + c(t, 'vOutro') + c(t, 'vIPI')
    if nota != c(t, 'vNF'): ruim.append(('vNF', nota, c(t, 'vNF')))
    dup = c(inf, 'dup/vDup')
    if dup and dup != c(t, 'vNF'): ruim.append(('dup', dup))
    ib = inf.find(NS + 'total/' + NS + 'IBSCBSTot')
    if ib is not None:
        for tot, item in {'vBCIBSCBS': 'gIBSCBS/vBC', 'vCBS': 'gCBS/vCBS', 'vIBSUF': 'gIBSUF/vIBSUF'}.items():
            s = sum(c(d, item) for d in inf.iterfind(NS + 'det'))
            if s != c(ib, tot): ruim.append((tot, c(ib, tot), s))
    ok('somas e impostos', not ruim, ruim)


def sobe_sefaz(tmp):
    """Certificados e servidor; devolve o servidor e o ambiente que o EMP precisa."""
    p = lambda n: os.path.join(tmp, n)
    def ossl(*a): subprocess.run(['openssl', *a], cwd=tmp, check=True, capture_output=True)
    ossl('req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', 'ca.key', '-out', 'ca.pem', '-days', '2', '-subj', '/CN=AC de teste')
    open(p('ext'), 'w').write('subjectAltName=DNS:localhost,IP:127.0.0.1\n')
    for quem, cn in (('c', f'METALURGICA TESTE LTDA:{CNPJ}'), ('s', 'localhost')):
        ossl('req', '-newkey', 'rsa:2048', '-nodes', '-keyout', quem + '.key', '-out', quem + '.csr', '-subj', '/CN=' + cn)
        ossl('x509', '-req', '-in', quem + '.csr', '-CA', 'ca.pem', '-CAkey', 'ca.key', '-CAcreateserial', '-out', quem + '.pem', '-days', '2', '-extfile', 'ext')
    ossl('pkcs12', '-export', '-in', 'c.pem', '-inkey', 'c.key', '-certfile', 'ca.pem', '-out', 'c.pfx', '-passout', 'pass:s3nha')
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(p('s.pem'), p('s.key')); ctx.load_verify_locations(p('ca.pem')); ctx.verify_mode = ssl.CERT_REQUIRED
    srv = ThreadingHTTPServer(('127.0.0.1', 0), Sefaz)
    srv.handle_error = lambda *a: None
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, dict(os.environ, NFE_CERT=p('c.pfx'), NFE_SENHA='s3nha', NFE_CA=p('ca.pem'), NFE_URL=f'https://127.0.0.1:{srv.server_port}', NO_PROXY='127.0.0.1')


def main():
    tmp = tempfile.mkdtemp()
    p = lambda n: os.path.join(tmp, n)
    srv, amb = sobe_sefaz(tmp)

    porta = 18000 + os.getpid() % 2000
    amb.update(ERP_PORTA=str(porta), ERP_DADOS=p('dados'), ERP_PLUGINS=p('nada'), ERP_TOKENS='adm:ana:admin,com:rui:comercial', ERP_CHAVE='5a' * 32)
    log = open(p('log'), 'w')
    proc = [None]
    def sobe():
        proc[0] = subprocess.Popen([VM, EMP], env=amb, stdout=log, stderr=log)
        for _ in range(100):
            try: api('GET', '/api/sistema/saude'); return
            except OSError: time.sleep(.05)
    abre = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
    def api(met, rota, f=None, tok='adm', cru=False):
        q = urllib.request.Request(f'http://127.0.0.1:{porta}{rota}', method=met, data=urllib.parse.urlencode(f or {}).encode() if met == 'POST' else None, headers={'Authorization': 'Bearer ' + tok})
        try:
            with abre(q, timeout=20) as r: s, b = r.status, r.read().decode()
        except urllib.error.HTTPError as e: s, b = e.code, e.read().decode()
        return (s, b) if cru else (s, json.loads(b))
    def espera(id, quer=None, lim=12):
        fim = time.time() + lim
        while time.time() < fim:
            n = api('GET', '/api/nfe/nota?id=' + id)[1]
            if not n['em_andamento'] and n['status'] != 'PROCESSANDO' and (quer is None or n['status'] == quer): return n
            time.sleep(.05)
        return n
    def emite(**f):
        s, n = api('POST', '/api/nfe/emitir', f)
        ok('emitir', s == 201, n)
        return n
    try:
        sobe()
        post = lambda r, **f: api('POST', r, f)
        for c, d, t, u in (('EIXO', 'Eixo usinado Ø 50 & "especial" <A>', 'PA', 'UN'), ('CHAPA', 'Chapa cortada', 'PA', 'KG')):
            post('/api/cadastros/produtos', codigo=c, descricao=d, unidade=u, tipo=t)
        for c in ('SP1', 'RJ1', 'PF1'): post('/api/pedidos/clientes', codigo=c, nome='Cliente ' + c)

        # nada configurado: tudo vira pendência, nada é gravado
        s, r = post('/api/nfe/emitir', cliente='SP1', itens='EIXO:1:10')
        ok('sem configuração: recusa e explica', s == 422 and any('emitente' in x for x in r['pendencias']) and any('NCM' in x for x in r['pendencias']), r)
        ender = dict(logradouro='Rua das Máquinas', numero='100', bairro='Distrito', cod_municipio='3550308', municipio='São Paulo', uf='SP', cep='01001-000', fone='(11) 4000-1000')
        emit = dict(ender, documento=CNPJ, nome='Metalúrgica Teste Ltda', ie='110.042.490.114', crt='3', serie=1, proximo=100)
        ok('CNPJ errado', post('/api/nfe/config', **dict(emit, documento=CNPJ[:-1] + str((int(CNPJ[-1]) + 1) % 10)))[0] == 422)
        ok('município de outra UF', post('/api/nfe/config', **dict(emit, cod_municipio='3304557'))[0] == 422)
        ok('comercial não configura', api('POST', '/api/nfe/config', emit, tok='com')[0] == 403)
        s, r = post('/api/nfe/config', **emit)
        ok('emitente', s == 200 and r['proximo'] == 100 and r['ambiente'] == '2' and r['certificado']['erro'] == '' and 's3nha' not in json.dumps(r), r)
        post('/api/nfe/produtos', codigo='EIXO', ncm='8483.10.90', origem=0, preco='37,45')
        post('/api/nfe/produtos', codigo='CHAPA', ncm='72085100', origem=2, preco='8.3333')
        ok('destinatário SP', post('/api/nfe/destinatarios', cliente='SP1', **dict(ender, documento='45.997.418/0001-53', nome='Comércio & Cia', ie='111111111111'))[0] == 201)
        rj = dict(ender, cod_municipio='3304557', municipio='Rio de Janeiro', uf='RJ', cep='20010000')
        post('/api/nfe/destinatarios', cliente='RJ1', **dict(rj, documento='33000167000101', nome='Indústria do Rio', ie='77777777'))
        ok('destinatário CPF', post('/api/nfe/destinatarios', cliente='PF1', **dict(ender, documento='529.982.247-25', nome='João da Silva'))[0] == 201)
        base = dict(operacao='venda', icms_cst='00', ipi_cst='50', ipi_aliq='5', pis_cst='01', pis_aliq='1,65', cofins_cst='01', cofins_aliq='7.6')
        ok('regra dentro', post('/api/nfe/regras', **dict(base, uf='DENTRO', cfop='5101', icms_aliq=18))[0] == 201)
        ok('regra fora', post('/api/nfe/regras', **dict(base, uf='FORA', cfop='6101', icms_aliq=12))[0] == 201)
        ok('regra por NCM com ST', post('/api/nfe/regras', **dict(base, uf='DENTRO', ncm='7208', cfop='5401', icms_cst='10', icms_aliq=18, st_mva='41.5', st_aliq=18))[0] == 201)
        ok('ICMS 20 e IBS 200', post('/api/nfe/regras', **dict(base, uf='RJ', ncm='72', cfop='6101', icms_cst='20', icms_aliq=12, icms_reducao='33.33', ibs_cst='200', ibs_classe='200003', ibs_reducao=60, cbs_reducao=60))[0] == 201)
        s, r = post('/api/nfe/regras', **dict(base, uf='SP', cfop='5101', icms_cst='51'))
        ok('CST não suportado é dito', s == 422 and '51' in r['erro'], r)

        post('/api/nfe/sefaz'); time.sleep(.4)
        ok('status do serviço', api('GET', '/api/nfe/config')[1]['sefaz'].startswith('107'), api('GET', '/api/nfe/config')[1]['sefaz'])

        # venda normal, com ST num item, frete, desconto e parcelas
        campos = dict(cliente='SP1', itens='EIXO:3;CHAPA:12,345:8,3333', valor_frete='100', desconto='10,01', prazos='30/60/90', frete=0, transp_documento='33000167000101', transp_nome='Rápido Ltda', placa='ABC1D23', placa_uf='SP', volumes=2, especie='CAIXA', peso_bruto='12.5', observacao='Linha 1\nLinha “2”')
        s, sim = api('POST', '/api/nfe/simular', campos)
        ok('simular não numera', s == 200 and not sim['pendencias'] and api('GET', '/api/nfe/config')[1]['proximo'] == 100, sim)
        n = emite(**campos)
        ok('número e valor', n['numero'] == 100 and n['valor'] == sim['totais']['nota'] and n['status'] == 'ASSINADA', n)
        t0 = time.time(); modo['v'] = 'lento'
        s, _ = post('/api/nfe/transmitir?id=' + n['id'])
        for _ in range(5): api('GET', '/api/producao/ordens')
        ok('a fábrica não espera a SEFAZ', s == 202 and time.time() - t0 < 1, time.time() - t0)
        ok('duas transmissões da mesma nota não', post('/api/nfe/transmitir?id=' + n['id'])[0] == 409)
        n = espera(n['id']); modo['v'] = 'normal'
        ok('autorizada', n['status'] == 'AUTORIZADA' and n['protocolo'], n)
        s, xml = api('GET', '/api/nfe/xml?id=' + n['id'], cru=True)
        x = etree.fromstring(xml.encode())
        valida(x, 'procNFe_v4.00.xsd'); confere_assinatura(x.find(NS + 'NFe'), 'infNFe')
        ok('texto preservado', tag(x, 'xProd') == 'Eixo usinado Ø 50 & "especial" <A>' and tag(x, 'infCpl') == 'Linha 1 Linha "2"', (tag(x, 'xProd'), tag(x, 'infCpl')))
        s, h = api('GET', '/api/nfe/danfe?id=' + n['id'], cru=True)
        ok('DANFE', s == 200 and n['protocolo'] in h and 'HOMOLOGAÇÃO' in h and '&lt;A&gt;' in h)
        if os.environ.get('GUARDAR'):
            open(os.environ['GUARDAR'] + '.html', 'w').write(h); open(os.environ['GUARDAR'] + '.xml', 'w').write(xml)

        # interestadual com redução; a linha cai depois de a SEFAZ autorizar
        modo['v'] = 'cai'
        b = emite(cliente='RJ1', itens='EIXO:7;CHAPA:1000')
        post('/api/nfe/transmitir?id=' + b['id']); b = espera(b['id'])
        ok('linha caiu: nota continua assinada', b['status'] == 'ASSINADA' and 'sem resposta' in b['motivo'], b)
        s, r = post('/api/nfe/inutilizar', de=b['numero'], motivo='numero pulado por engano')
        ok('não inutiliza o que pode estar autorizado', s == 422, r)
        modo['v'] = 'normal'; proc[0].kill(); proc[0].wait(); sobe()
        post('/api/nfe/transmitir?id=' + b['id']); b = espera(b['id'], 'AUTORIZADA')
        ok('após kill -9: duplicidade vira autorizada', b['status'] == 'AUTORIZADA', b)
        ok('foi o mesmo XML', recebidas[-1] == recebidas[-2])

        # recibo (assíncrona), consumidor pessoa física
        modo['v'] = 'recibo'
        c = emite(cliente='PF1', itens='EIXO:1', pagamento=17); post('/api/nfe/transmitir?id=' + c['id']); modo['v'] = 'normal'
        c = espera(c['id'], 'AUTORIZADA')
        ok('por recibo, consultando sozinha', c['status'] == 'AUTORIZADA', c)

        # rejeição: corrige e reaproveita o número
        modo['v'] = 'rejeita'
        d = emite(cliente='SP1', itens='EIXO:1', pagamento=90); post('/api/nfe/transmitir?id=' + d['id']); d = espera(d['id'], 'REJEITADA')
        ok('rejeitada com o motivo', d['status'] == 'REJEITADA' and d['cstat'] == '778', d)
        modo['v'] = 'normal'
        s, d2 = post('/api/nfe/refazer?id=' + d['id'])
        ok('refeita com o mesmo número', s == 201 and d2['numero'] == d['numero'] and d2['status'] == 'ASSINADA', d2)
        modo['v'] = 'parado'; post('/api/nfe/transmitir?id=' + d['id']); d = espera(d['id'])
        ok('serviço parado não rejeita a nota', d['status'] == 'ASSINADA' and d['cstat'] == '108', d)
        modo['v'] = 'normal'; post('/api/nfe/transmitir?id=' + d['id']); d = espera(d['id'], 'AUTORIZADA')
        ok('e depois autoriza', d['status'] == 'AUTORIZADA', d)

        # eventos
        ok('justificativa curta', post('/api/nfe/cancelar?id=' + n['id'], motivo='erro')[0] == 422)
        post('/api/nfe/corrigir?id=' + n['id'], texto='Transportador correto: Rápido & Cia'); m = espera(n['id'])
        ok('carta de correção', m['correcoes'] == 1, m)
        modo['v'] = 'cai'; post('/api/nfe/corrigir?id=' + n['id'], texto='Transportador correto: outro'); espera(n['id']); modo['v'] = 'normal'
        for q in (2, 3):
            post('/api/nfe/corrigir?id=' + n['id'], texto='Transportador correto: outro'); m = espera(n['id'])
            ok(f'carta com resposta perdida não trava a próxima ({q})', m['correcoes'] == q, m)
        post('/api/nfe/cancelar?id=' + n['id'], motivo='Preenchimento incorreto dos dados'); m = espera(n['id'], 'CANCELADA')
        ok('cancelada', m['status'] == 'CANCELADA', m)
        ev = etree.fromstring(api('GET', '/api/nfe/xml?evento=cancelamento&id=' + n['id'], cru=True)[1].encode())
        ok('XML do cancelamento guardado', tag(ev, 'nProt') == n['protocolo'])
        modo['v'] = 'cai'; post('/api/nfe/cancelar?id=' + b['id'], motivo='Preenchimento incorreto dos dados'); espera(b['id'])
        modo['v'] = 'normal'; post('/api/nfe/cancelar?id=' + b['id'], motivo='Preenchimento incorreto dos dados'); m = espera(b['id'], 'CANCELADA')
        ok('cancelamento com linha caída se confirma', m['status'] == 'CANCELADA', m)

        # inutilização de um número pulado
        post('/api/nfe/config', **dict(emit, proximo=107))
        ok('não inutiliza número autorizado', post('/api/nfe/inutilizar', de=103, ate=105, motivo='numero pulado por engano')[0] == 422)
        post('/api/nfe/inutilizar', de=104, ate=106, motivo='numero pulado por engano'); time.sleep(.4)
        ok('inutilizados', api('GET', '/api/nfe/nota?id=2-1-105')[1].get('status') == 'INUTILIZADA', api('GET', '/api/nfe/config')[1]['sefaz'])
        n5 = emite(cliente='SP1', itens='EIXO:1'); ok('numeração segue', n5['numero'] == 107, n5)

        # Simples Nacional
        post('/api/nfe/config', **dict(emit, crt='1', proximo=200))
        s, r = post('/api/nfe/emitir', cliente='SP1', itens='EIXO:1')
        ok('Simples com regra do regime normal é recusado', s == 422 and 'CSOSN' in r['erro'], r)
        post('/api/nfe/regras', operacao='venda', uf='SP', cfop='5101', icms_cst='101', sn_credito='2.33', pis_cst='49', cofins_cst='49')
        e = emite(cliente='SP1', itens='EIXO:2'); post('/api/nfe/transmitir?id=' + e['id']); e = espera(e['id'], 'AUTORIZADA')
        ok('Simples autorizada', e['status'] == 'AUTORIZADA', e)

        # nota de produção vira contas a receber; a de homologação, não
        ok('homologação não gera título', api('GET', '/api/financeiro/titulos?todos=1')[1] == [])
        post('/api/nfe/config', **dict(emit, crt='1', ambiente='1', proximo=1))
        post('/api/financeiro/config', chave='+55 11 98765-4321', nome='Metalúrgica Teste', cidade='São Paulo')
        e = emite(cliente='SP1', itens='EIXO:7', prazos='30/60/90'); post('/api/nfe/transmitir?id=' + e['id']); e = espera(e['id'], 'AUTORIZADA')
        dups = etree.fromstring(api('GET', '/api/nfe/xml?id=' + e['id'], cru=True)[1].encode()).findall('.//{*}dup')
        tit = [v['titulo'] for v in api('GET', '/api/financeiro/titulos')[1]]
        ok('um título por duplicata, com valor e vencimento do XML', len(tit) == 3 and [(x['vencimento'], x['valor']) for x in tit] == [(tag(d, 'dVenc'), round(float(tag(d, 'vDup')) * 100)) for d in dups], (e, tit))
        ok('os títulos somam a nota', sum(x['valor'] for x in tit) == e['valor'] and tit[0]['pessoa'] == 'SP1' and tit[0]['nota'] == e['id'], tit)
        ok('cobrança por Pix', 'br.gov.bcb.pix' in api('GET', '/api/financeiro/pix?id=1')[1].get('codigo', ''))
        v = emite(cliente='SP1', itens='EIXO:1', pagamento='17'); post('/api/nfe/transmitir?id=' + v['id']); espera(v['id'], 'AUTORIZADA')
        tit = [x['titulo'] for x in api('GET', '/api/financeiro/titulos')[1]]
        ok('à vista é um título só', len(tit) == 4 and tit[3]['valor'] == v['valor'], tit)
        post('/api/nfe/cancelar?id=' + e['id'], motivo='Preenchimento incorreto dos dados'); espera(e['id'], 'CANCELADA')
        tit = [x['titulo']['status'] for x in api('GET', '/api/financeiro/titulos')[1]]
        ok('nota cancelada cancela os títulos', tit == ['CANCELADO'] * 3 + ['ABERTO'], tit)

        # o que está no disco não mostra ninguém
        cru = b''.join(open(os.path.join(r, f), 'rb').read() for r, _, fs in os.walk(p('dados')) for f in fs)
        achou = [x for x in ('Metalúrgica', 'SP1', 'Rápido', '33000167000101', 's3nha', '5511987654321', '<infNFe', 'EIXO') if x.encode() in cru]
        ok('dados cifrados em repouso', len(cru) > 100000 and not achou, achou)
        print(open(p('log')).read()[-1500:] if falhas else '', end='')
    finally:
        proc[0].kill(); srv.shutdown(); shutil.rmtree(tmp, ignore_errors=True)
    print(f'{falhas} falha(s)')
    return 1 if falhas else 0


if __name__ == '__main__':
    sys.exit(main())
