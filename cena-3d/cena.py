# Cena 3D da AB TEAM: anilha com a logo, prato com arroz, feijão, frango grelhado e salada, e barra.
# uso: python cena.py <modo> <saida.png> <largura> <altura> <amostras> [chave=valor ...]
import bpy, sys, math, random, re
from mathutils import Vector, Matrix, Euler, noise

modo, saida, W, H, SPP = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
op = dict(a.split('=') for a in sys.argv[6:])
F = lambda k, d: float(op.get(k, d))
random.seed(7)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
col = sc.collection

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16)/255 for i in (0, 2, 4)]
    return tuple((x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4) for x in c) + (1,)

# ---------- materiais ----------
def mat(nome, cor, rug=.5, metal=0, casaco=0, sss=0, sssr=(1, .6, .4), escala=.05, spec=.5, bump=None, casaco_rug=.05):
    m = bpy.data.materials.new(nome); m.use_nodes = True
    n = m.node_tree; b = n.nodes.get('Principled BSDF')
    if b is None:
        n.nodes.clear(); o = n.nodes.new('ShaderNodeOutputMaterial'); b = n.nodes.new('ShaderNodeBsdfPrincipled'); n.links.new(b.outputs[0], o.inputs[0])
    b.inputs['Base Color'].default_value = lin(cor) if isinstance(cor, str) else cor
    b.inputs['Roughness'].default_value = rug
    b.inputs['Metallic'].default_value = metal
    b.inputs['Coat Weight'].default_value = casaco
    b.inputs['Coat Roughness'].default_value = casaco_rug
    b.inputs['Specular IOR Level'].default_value = spec
    if sss:
        b.inputs['Subsurface Weight'].default_value = sss
        b.inputs['Subsurface Radius'].default_value = sssr
        b.inputs['Subsurface Scale'].default_value = escala
    if bump:
        esc, forca, dist = bump
        t = n.nodes.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value = esc; t.inputs['Detail'].default_value = 4
        c = n.nodes.new('ShaderNodeTexCoord'); n.links.new(c.outputs['Object'], t.inputs['Vector'])
        u = n.nodes.new('ShaderNodeBump'); u.inputs['Strength'].default_value = forca; u.inputs['Distance'].default_value = dist
        n.links.new(t.outputs[0], u.inputs['Height']); n.links.new(u.outputs[0], b.inputs['Normal'])
    return m

def varia(m, forca=.12):
    """cada cópia recebe um tom levemente diferente"""
    n = m.node_tree; b = n.nodes['Principled BSDF']; cor = b.inputs['Base Color'].default_value[:]
    i = n.nodes.new('ShaderNodeObjectInfo'); h = n.nodes.new('ShaderNodeHueSaturation')
    h.inputs['Color'].default_value = cor
    r = n.nodes.new('ShaderNodeMapRange'); r.inputs['To Min'].default_value = 1-forca; r.inputs['To Max'].default_value = 1+forca
    n.links.new(i.outputs['Random'], r.inputs['Value']); n.links.new(r.outputs[0], h.inputs['Value'])
    n.links.new(h.outputs[0], b.inputs['Base Color'])

ROXO = op.get('roxo', '#7208ff')
M = {}
M['borracha'] = mat('borracha', ROXO, .46, casaco=.25, casaco_rug=.35, bump=(90, .05, .01))
M['branco'] = mat('branco', '#f4f1ee', .42, casaco=.2, casaco_rug=.3)
M['aco'] = mat('aco', '#d8d8de', .16, metal=1)
M['aco2'] = mat('aco2', '#b9b9c2', .28, metal=1)
M['louca'] = mat('louca', '#d9d5d8', .18, casaco=.7, casaco_rug=.08)
M['esmalte'] = mat('esmalte', ROXO, .16, casaco=.8)
M['arroz'] = mat('arroz', '#f4ecdd', .45, casaco=.12, casaco_rug=.3, sss=.25, sssr=(1, .9, .75), escala=.04); varia(M['arroz'], .05)
M['feijao'] = mat('feijao', '#1d0f16', .3, casaco=.7, casaco_rug=.16); varia(M['feijao'], .45)
M['caldo'] = mat('caldo', '#150a0c', .12, casaco=1, casaco_rug=.04)
def pinta(m, borra=0):
    """usa a cor gravada em cada ponto da malha"""
    n = m.node_tree; b = n.nodes['Principled BSDF']; a = n.nodes.new('ShaderNodeVertexColor'); a.layer_name = 'cor'
    n.links.new(a.outputs['Color'], b.inputs['Base Color']); return m
M['folha'] = pinta(mat('folha', '#5fae2a', .42, casaco=.22, casaco_rug=.28, sss=.3, sssr=(.5, 1, .15), escala=.03, bump=(38, .25, .006)))
M['casca'] = pinta(mat('casca', '#c98a45', .5, casaco=.28, casaco_rug=.3, sss=.12, sssr=(1, .5, .2), escala=.03, bump=(60, .6, .008)))
M['frango'] = mat('frango', '#fbeedd', .5, casaco=.25, casaco_rug=.3, sss=.35, sssr=(1, .6, .35), escala=.04, bump=(46, .45, .008))
M['pepino'] = pinta(mat('pepino', '#d5e8a8', .25, casaco=.6, casaco_rug=.1, sss=.4, sssr=(.7, 1, .4), escala=.04))
M['tomate'] = mat('tomate', '#d5200f', .14, casaco=.9, casaco_rug=.05, sss=.25, sssr=(1, .2, .1), escala=.04)

# ---------- ajudas ----------
def obj(nome, dados, pai=None, m=None):
    o = bpy.data.objects.new(nome, dados); col.objects.link(o)
    if pai: o.parent = pai
    if m: dados.materials.append(M[m])
    return o

def torno(nome, perfil, m, pai=None, seg=192, fecha=False):
    """gira um perfil (raio, altura) em volta do eixo Z"""
    v, f = [], []; n = len(perfil)
    for i in range(seg):
        a = 2*math.pi*i/seg
        for r, z in perfil: v.append((r*math.cos(a), r*math.sin(a), z))
    for i in range(seg):
        for j in range(n-1 if not fecha else n):
            a, b = i*n+j, i*n+(j+1) % n; c, d = ((i+1) % seg)*n+(j+1) % n, ((i+1) % seg)*n+j
            f.append((a, d, c, b))
    me = bpy.data.meshes.new(nome); me.from_pydata(v, [], f); me.validate(); me.update()
    for p in me.polygons: p.use_smooth = True
    o = obj(nome, me, pai, m)
    return o

def arred(pts, r=.02, n=6):
    """arredonda os cantos de um perfil"""
    out = [pts[0]]
    for i in range(1, len(pts)-1):
        p, a, b = Vector(pts[i]), Vector(pts[i-1]), Vector(pts[i+1])
        da, db = (a-p), (b-p); k = min(r, da.length*.48, db.length*.48)
        A, B = p+da.normalized()*k, p+db.normalized()*k
        for t in range(n+1):
            t /= n; out.append(tuple(A.lerp(p, t).lerp(p.lerp(B, t), t)))
    out.append(pts[-1]); return out

def curva(nome, subs, extr, m, pai, chanfro=.006):
    c = bpy.data.curves.new(nome, 'CURVE'); c.dimensions = '2D'; c.fill_mode = 'BOTH'; c.extrude = extr; c.bevel_depth = chanfro; c.bevel_resolution = 3; c.resolution_u = 24
    for pts in subs:
        s = c.splines.new('BEZIER'); s.bezier_points.add(len(pts)-1); s.use_cyclic_u = True
        for bp, (co, hl, hr) in zip(s.bezier_points, pts):
            bp.co = (*co, 0); bp.handle_left = (*hl, 0); bp.handle_right = (*hr, 0); bp.handle_left_type = bp.handle_right_type = 'FREE'
    return obj(nome, c, pai, m)

AB = "M628 501H775L718 377H1062C1160 377 1233 450 1233 548C1233 612 1200 656 1146 685C1220 705 1264 765 1264 842C1264 950 1180 1028 1055 1028H875L815 887H1030C1068 887 1094 860 1094 824C1094 787 1068 761 1030 761H781L731 640L530 1153H358ZM795 520H1010C1048 520 1072 545 1072 580C1072 616 1048 641 1010 641H850Z"
def caminho(d, cx, cy, e):
    """lê o desenho da logo e devolve pontos bezier"""
    toks = re.findall(r'[MHLCVZ]|-?\d+\.?\d*', d); i = 0; subs = []; at = None; p = (0, 0)
    T = lambda x, y: ((x-cx)*e, -(y-cy)*e)
    def novo(q): at.append([q, q, q])
    while i < len(toks):
        c = toks[i]; i += 1
        if c == 'M': p = (float(toks[i]), float(toks[i+1])); i += 2; at = []; subs.append(at); novo(p)
        elif c == 'H': p = (float(toks[i]), p[1]); i += 1; novo(p)
        elif c == 'V': p = (p[0], float(toks[i])); i += 1; novo(p)
        elif c == 'L': p = (float(toks[i]), float(toks[i+1])); i += 2; novo(p)
        elif c == 'C':
            while i < len(toks) and re.match(r'-?\d', toks[i]):
                a = [float(t) for t in toks[i:i+6]]; i += 6
                at[-1][2] = (a[0], a[1]); p = (a[4], a[5]); at.append([p, (a[2], a[3]), p])
        elif c == 'Z':
            if at[0][0] == at[-1][0] and len(at) > 1: at[0][1] = at[-1][1]; at.pop()
    return [[(T(*a), T(*b), T(*c)) for a, b, c in s] for s in subs]

def vazio(nome):
    o = bpy.data.objects.new(nome, None); col.objects.link(o); return o

def inst(nome, me, lista, pai):
    for k, (loc, rot, esc) in enumerate(lista):
        o = bpy.data.objects.new(nome, me); col.objects.link(o); o.parent = pai
        o.location = loc; o.rotation_euler = rot; o.scale = esc if hasattr(esc, '__len__') else (esc,)*3

# ---------- anilha (raio 1, face para +Z) ----------
def anilha(furo=False, letras='centro'):
    g = vazio('anilha'); e = .30
    dentro = .17 if furo else 0
    perfil = [(dentro, -e/2), (.86, -e/2), (.90, -e/2+.03), (1, -e/2+.03), (1, e/2-.03), (.93, e/2-.0), (.885, e/2), (.865, e/2-.05), (.24 if furo else .02, e/2-.05)]
    if furo: perfil += [(.235, e/2-.05), (.225, e/2-.015), (.17, e/2-.015), (.17, -e/2)]
    else: perfil += [(0, e/2-.05)]
    torno('disco', arred(perfil, .028, 7), 'borracha', g)
    zf = e/2-.05
    # aro branco, como na logo
    torno('aro', arred([(.800, zf-.01), (.800, zf+.014), (.826, zf+.014), (.826, zf-.01)], .006, 4), 'branco', g)
    if furo:
        torno('miolo', arred([(.115, e/2-.02), (.115, e/2+.012), (.205, e/2+.012), (.215, e/2-.02)], .012, 5), 'aco', g)
    if letras == 'centro':
        k = .813/640
        o = curva('AB', caminho(AB, 768, 768, k), .03, 'branco', g); o.location = (0, 0, zf+.002)
    elif letras == 'topo':
        k = .66/776
        o = curva('AB', caminho(AB, 811, 765, k), .020, 'branco', g); o.location = (-.015, .49, zf+.002)
        t = bpy.data.curves.new('team', 'FONT'); t.body = 'TEAM'; t.align_x = 'CENTER'; t.align_y = 'CENTER'; t.size = F('tteam', .37); t.extrude = .018; t.bevel_depth = .004
        if 'fonte' in op: t.font = bpy.data.fonts.load(op['fonte'])
        q = obj('team', t, g, 'branco'); q.location = (0, -.49, zf+.002)
    return g

# ---------- prato (raio 1, comida para +Z) ----------
def malha_grao(nome, comp, raio, m, seg=10, an=9, curva_=0, achata=1):
    v, f = [], []
    for i in range(an+1):
        t = i/an; x = (t-.5)*comp; r = raio*max(0, 1-(abs(2*t-1))**3.2)**.5
        for j in range(seg):
            a = 2*math.pi*j/seg; v.append((x, r*math.cos(a)+curva_*(1-(2*t-1)**2), r*math.sin(a)*achata))
    for i in range(an):
        for j in range(seg): f.append((i*seg+j, i*seg+(j+1) % seg, (i+1)*seg+(j+1) % seg, (i+1)*seg+j))
    me = bpy.data.meshes.new(nome); me.from_pydata(v, [], f); me.update()
    for p in me.polygons: p.use_smooth = True
    me.materials.append(M[m]); return me

def mistura(a, b, t):
    t = max(0, min(1, t)); return tuple(x+(y-x)*t for x, y in zip(a, b))

def malha_cor(nome, v, f, cores, mats, idx=None):
    me = bpy.data.meshes.new(nome); me.from_pydata(v, [], f)
    c = me.color_attributes.new('cor', 'FLOAT_COLOR', 'POINT')
    for k, q in enumerate(cores): c.data[k].color = q
    for m in mats: me.materials.append(M[m])
    for k, p in enumerate(me.polygons):
        p.use_smooth = True
        if idx: p.material_index = idx[k]
    me.update(); return me

def folha(nome, tam, sem):
    """folha de alface: nasce clara no talo e vai abrindo em babados"""
    R, A = 26, 84; v, f, c = [], [], []; sp = 2.15
    claro, meio, forte = lin('#e4f0b4'), lin('#7cc52f'), lin('#3c9417')
    for i in range(R+1):
        r = i/R
        for j in range(A+1):
            t = j/A*2-1; a = t*sp; bab = r**2.4
            raio = tam*r*(1-.20*abs(t)**2+.05*math.sin(a*9+sem)*r+.03*math.sin(a*23+sem*2)*r)
            x, y = raio*math.cos(a)*1.05, raio*math.sin(a)*.86
            z = tam*(.34*r*r*(.5+.5*t*t) + bab*(.105*math.sin(a*8+sem)+.075*math.sin(a*15+sem*1.7)+.035*math.sin(a*31+sem*3)))
            z += tam*.10*noise.noise(Vector((x*9, y*9, sem)))*r
            nerv = math.exp(-(t*r*9)**2)*(1-r*.7)
            z -= tam*.05*nerv
            v.append((x-tam*.3, y, z))
            q = mistura(mistura(claro, meio, (r-.10)*2.4), forte, (r-.52)*1.7+.35*noise.noise(Vector((x*14, y*14, sem+4))))
            veia = max(0, 1-abs(math.sin(a*5.5+r*.8))*9)*(1-r)*.55
            c.append(mistura(q, claro, max(nerv*.85, veia)))
    for i in range(R):
        for j in range(A): k = i*(A+1)+j; f.append((k, k+A+1, k+A+2, k+1))
    me = malha_cor(nome, v, f, c, ['folha']); return me

def file_frango(pai, comp=.62, larg=.40, alt_=.10, fatias=5):
    """filé grelhado e fatiado: por fora dourado com marcas da grelha, por dentro branquinho"""
    dour, esc, marca, ouro, claro = lin('#c98740'), lin('#8a4a1b'), lin('#341607'), lin('#e2ad60'), lin('#efd3a2')
    def corte(u):   # filé de peito: cabeça larga e arredondada, afinando torto até a ponta
        p = (0, .62), (.06, .86), (.18, 1.0), (.36, 1.02), (.55, .90), (.72, .74), (.86, .56), (.95, .36), (1, .17)
        for (a, x), (b, y) in zip(p, p[1:]):
            if u <= b: t = (u-a)/(b-a); w = x+(y-x)*t; break
        return larg*w/2, alt_*(.62+.42*min(1, u*5))*(1-.42*max(0, u-.35)), .05*math.sin(u*3.6)
    na, nx = 72, 22; cortes = [0]+[(k+random.uniform(-.12, .12))/fatias for k in range(1, fatias)]+[1]
    for k in range(fatias):
        u0, u1 = cortes[k], cortes[k+1]; v, f, c, idx = [], [], [], []; xc = (u0+u1)/2*comp
        for i in range(nx+1):
            q = i/nx; u = u0+(u1-u0)*q; w, h, ey = corte(u); fim = 0
            if k == 0: fim = max(0, 1-q*3.2)
            if k == fatias-1: fim = max(0, 1-(1-q)*3.2)
            red = (1-fim**2.2*.97)**.5; dobra = (.97+.03*min(1, min(q, 1-q)*9))*red
            for j in range(na):
                a = 2*math.pi*j/na; ca, sa = math.cos(a), math.sin(a)
                y = w*math.copysign(abs(ca)**.62, ca)*dobra; z = (h*abs(sa)**.60 if sa > 0 else -h*.12*abs(sa)**.6)*dobra
                X0 = u*comp; y += ey
                on = noise.noise(Vector((X0*6, y*6, 1.3))); o2 = noise.noise(Vector((X0*19, y*19, 4)))
                y += .022*on*(1-abs(sa)*.6); z += (.020*on+.006*o2)*max(0, sa)
                X = X0+.34*y; v.append((X-xc, y, z))   # corte na diagonal
                m = on*.55+o2*.45+noise.noise(Vector((X*55, y*55, 7)))*.30
                b = mistura(mistura(dour, ouro, .30+1.1*m), claro, -.15+.9*noise.noise(Vector((X*9, y*9, 11))))
                b = mistura(b, esc, .10+.95*max(0, 1-max(0, sa)*1.7)+m*.7)
                l = ((X*.86-y*.60)/.098+.10*on+.05*o2) % 1; g = max(0, 1-abs(l-.5)/.24); g = min(1, g*2.2)*max(0, min(1, sa*3-.5))*max(.35, min(1, .85+1.1*m))
                c.append(mistura(b, marca, g))
        for i in range(nx):
            for j in range(na): f.append((i*na+j, i*na+(j+1) % na, (i+1)*na+(j+1) % na, (i+1)*na+j)); idx.append(0)
        # tampas do corte, com malha própria para a quina ficar marcada
        for ponta, base_ in ((0, 0), (1, nx*na)):
            ini = len(v)
            for j in range(na): v.append(v[base_+j]); c.append(ouro)
            f.append(tuple(range(ini, ini+na)) if ponta else tuple(range(ini+na-1, ini-1, -1))); idx.append(1)
        me = malha_cor('fatia', v, f, c, ['casca', 'frango'], idx)
        o = obj('fatia', me, pai); o.location = (xc+(k-(fatias-1)/2)*.017-comp/2, .008*(-1)**k, .004*k); o.rotation_euler = (.03*(-1)**k, -.10-.02*k, .025*math.sin(k*2.3))

def pepino(nome, r=.105, e=.020):
    casca, borda, polpa, sem_ = lin('#1f5a14'), lin('#9fcb5c'), lin('#dcebb4'), lin('#c3dc8c'); v, f, c = [], [], []; na, nr = 72, 18
    for lado in (1, -1):
        for i in range(nr+1):
            q = i/nr
            for j in range(na):
                a = 2*math.pi*j/na; rr = r*q*(1+.008*math.sin(a*12)); z = lado*e/2*(1 if q < .96 else .75)
                gomo = max(0, math.cos(a*3))**2*math.exp(-((q-.42)/.17)**2); sm = gomo*max(0, math.sin(a*27)*math.sin(q*44)); z += -lado*.0035*gomo+lado*.004*sm
                v.append((rr*math.cos(a), rr*math.sin(a), z))
                c.append(casca if q > .965 else mistura(mistura(polpa, sem_, gomo), borda, (q-.78)*5) if sm < .3 else lin('#f1f3cf'))
    n = (nr+1)*na
    for s_ in (0, n):
        for i in range(nr):
            for j in range(na):
                q = (s_+i*na+j, s_+(i+1)*na+j, s_+(i+1)*na+(j+1) % na, s_+i*na+(j+1) % na); f.append(q if not s_ else q[::-1])
    for j in range(na): a, b = nr*na+j, nr*na+(j+1) % na; f.append((a, a+n, b+n, b))
    return malha_cor(nome, v, f, c, ['pepino'])

def prato():
    g = vazio('prato')
    perfil = [(0, -.03), (.62, -.03), (.70, -.012), (.985, .125), (1.0, .150), (.985, .165), (.70, .036), (.62, .02), (0, .02)]
    torno('louca', arred(perfil, .05, 8), 'louca', g)
    torno('borda', arred([(.955, .112), (.988, .120), (1.012, .150), (.988, .176), (.950, .160), (.940, .152)], .012, 6), 'esmalte', g)
    louca = g; g = vazio('comida'); g.parent = louca; g.scale = (F('comida', 1),)*3; ex = F('espelho', 1)
    base = .02; FX, FY = .31*ex, F('feijy', .24); AX = -.27*ex; AY = F('ay_', .26)
    def alt(x, y, cx, cy, rx, ry, h):
        d = ((x-cx)/rx)**2+((y-cy)/ry)**2
        return h*max(0, 1-d)**.62
    # --- feijão com caldo (embaixo de tudo, à direita) ---
    fe = [malha_grao('fj%d' % i, .098+.012*i, .031+.002*i, 'feijao', 14, 12, .008+.004*i, .86) for i in range(3)]
    # caldo: mancha lisa
    pts = []; nn = 90
    for i in range(nn):
        a = 2*math.pi*i/nn; r = 1+.05*math.sin(3*a+1)+.035*math.sin(7*a)+.02*math.sin(11*a+2)
        pts.append((FX+.40*r*math.cos(a), FY+.45*r*math.sin(a)))
    v = [(FX, FY, base+.052)]+[(x, y, base+.004) for x, y in pts]+[(FX+(x-FX)*.93, FY+(y-FY)*.93, base+.040) for x, y in pts]
    f = []
    for i in range(nn):
        j = (i+1) % nn; f += [(1+i, 1+j, 1+nn+j, 1+nn+i), (1+nn+i, 1+nn+j, 0)]
    me = bpy.data.meshes.new('caldo'); me.from_pydata(v, [], f); me.update()
    for p in me.polygons: p.use_smooth = True
    obj('caldo', me, g, 'caldo')
    L = [[], [], []]; postos = []
    tent = 0
    while len(postos) < int(F('feijoes', 230)) and tent < 60000:
        tent += 1
        a, r = random.uniform(0, 6.283), math.sqrt(random.random())
        x, y = FX+.385*r*math.cos(a), FY+.435*r*math.sin(a)
        cam = 0
        for (px, py, pz) in postos:
            if (px-x)**2+(py-y)**2 < .058**2: cam = max(cam, pz+.036)
        lim = .035+alt(x, y, FX, FY, .42, .47, F('morrof', .15))
        z = max(base+.045, cam if cam else 0)
        if z > base+.03+lim: continue
        postos.append((x, y, z))
        L[random.randrange(3)].append(((x, y, z), (random.uniform(-.5, .5), random.uniform(-.45, .45), random.uniform(0, 6.28)), random.uniform(.9, 1.1)))
    for me, l in zip(fe, L): inst('feijao', me, l, g)
    # --- arroz: monte à esquerda ---
    gr = [malha_grao('ar%d' % i, .092+.008*i, .0150+.0008*i, 'arroz', 10, 9, .004*i) for i in range(3)]
    L = [[], [], []]; N = int(F('arroz', 3400)); n = 0
    cx, cy, rx, ry, h = AX, AY, .45, .46, F('morro', .27)
    while n < N:
        a, r = random.uniform(0, 6.283), random.random()**.5
        bor = 1+.07*noise.noise(Vector((math.cos(a)*2, math.sin(a)*2, 3)))
        x, y = cx+rx*r*bor*math.cos(a), cy+ry*r*bor*math.sin(a)
        if (x*x+y*y) > .70**2: continue
        top = alt(x, y, cx, cy, rx*1.04, ry*1.04, h)+.022*noise.noise(Vector((x*7, y*7, 0)))+.012*noise.noise(Vector((x*17, y*17, 5)))
        z = base+max(.012, top)-abs(random.gauss(0, .020))
        dx = alt(x+.01, y, cx, cy, rx*1.04, ry*1.04, h)-alt(x-.01, y, cx, cy, rx*1.04, ry*1.04, h)
        dy = alt(x, y+.01, cx, cy, rx*1.04, ry*1.04, h)-alt(x, y-.01, cx, cy, rx*1.04, ry*1.04, h)
        nrm = Vector((-dx/.02, -dy/.02, 1)).normalized()
        q = nrm.to_track_quat('Z', 'Y') @ Euler((random.gauss(0, .30), random.gauss(0, .34), random.uniform(0, 6.283))).to_quaternion()
        L[random.randrange(3)].append(((x, y, z+.004), q.to_euler(), random.uniform(.9, 1.12))); n += 1
    # miolo do monte, para não aparecer buraco
    v, f = [(cx, cy, base+h-.03)], []; an, sg = 14, 60
    for i in range(1, an+1):
        r = i/an*.90
        for j in range(sg):
            a = 6.283185*j/sg; x, y = cx+rx*r*math.cos(a), cy+ry*r*math.sin(a); v.append((x, y, base+max(0, alt(x, y, cx, cy, rx*1.0, ry*1.0, h)-.045) if x*x+y*y < .64**2 else base-.02))
    for j in range(sg): f.append((0, 1+j, 1+(j+1) % sg))
    for i in range(an-1):
        for j in range(sg): f.append((1+i*sg+j, 1+(i+1)*sg+j, 1+(i+1)*sg+(j+1) % sg, 1+i*sg+(j+1) % sg))
    me = bpy.data.meshes.new('miolo'); me.from_pydata(v, [], f); me.update()
    for p in me.polygons: p.use_smooth = True
    obj('miolo', me, g, 'arroz')
    for me, l in zip(gr, L): inst('arroz', me, l, g)
    # --- salada: folhas de alface em camadas, pepino e tomatinho ---
    if F('salada', 1):
        SX, SY = F('sx', .02), F('sy', -.38)
        nf = int(F('folhas', 17))
        for i in range(nf):
            volta = i/nf; ext = i < nf*.62     # primeiro a roda de fora, depois o miolo
            a = 2.399*i+.4; r = (.27 if ext else .10)*random.uniform(.8, 1.1)
            x, y = SX+r*1.25*math.cos(a), SY+r*.62*math.sin(a)
            me = folha('fo%d' % i, random.uniform(.20, .25) if ext else random.uniform(.15, .19), i*1.37)
            o = obj('folha', me, g); so = o.modifiers.new('e', 'SOLIDIFY'); so.thickness = .0035
            o.location = (x, y, base+.035+(.02 if ext else .085)+.05*volta); o.rotation_euler = (random.uniform(-.25, .25), (-.10 if ext else -.45)+random.uniform(-.15, .1), a+random.uniform(-.4, .4))
        pe = pepino('pep')
        for x, y, z, ax, ay_, az in ((.27, -.30, .150, -.30, .42, .3), (.36, -.38, .125, -.25, .62, 1.1), (.18, -.40, .165, .55, .10, 2)):
            o = bpy.data.objects.new('pepino', pe); col.objects.link(o); o.parent = g; o.location = (SX+x, SY+y+.38-F('psy', .0), base+z); o.rotation_euler = (ax, ay_, az)
        for x, y, z, t in ((-.27, -.30, .165, .078), (-.36, -.40, .130, .072), (.05, -.50, .150, .070)):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=t)
            o = bpy.context.object; o.data.materials.append(M['tomate']); o.parent = g; o.location = (SX+x, SY+y+.38, base+z); o.scale = (1, 1, .93)
            for p in o.data.polygons: p.use_smooth = True
    # --- filé de frango grelhado, encostado no arroz ---
    if F('frango', 1):
        fr = vazio('frango'); fr.parent = g
        fr.location = (F('frx', -.20), F('fry', .06), base+F('frz', .20)); fr.rotation_euler = (F('frt', .42), F('frv', .0), F('frg', .10))
        file_frango(fr, F('frc', .66), F('frl', .40))
    return louca

# ---------- barra (eixo X) ----------
def barra(x0, x1, raio=.062):
    g = vazio('barra')
    def cil(n, r, a, b, m, ch=.006):
        o = torno(n, arred([(0, a), (r, a), (r, b), (0, b)], ch, 4), m, g, 96); o.rotation_euler = (0, math.pi/2, 0); return o
    cil('haste', raio, x0, x1, 'aco')
    return g, cil

# ---------- luz ----------
def area(nome, loc, alvo, tam, forca, cor='#ffffff', tamy=None):
    l = bpy.data.lights.new(nome, 'AREA'); l.energy = forca; l.color = lin(cor)[:3]; l.size = tam
    if tamy: l.shape = 'RECTANGLE'; l.size_y = tamy
    o = bpy.data.objects.new(nome, l); col.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(alvo)-Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o

def mundo(cor, f):
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    b = w.node_tree.nodes.get('Background')
    if b is None:
        b = w.node_tree.nodes.new('ShaderNodeBackground'); o = w.node_tree.nodes.new('ShaderNodeOutputWorld'); w.node_tree.links.new(b.outputs[0], o.inputs[0])
    b.inputs[0].default_value = lin(cor); b.inputs[1].default_value = f

def camera(loc, alvo, lente=50, orto=None, sx=0, sy=0):
    c = bpy.data.cameras.new('c'); o = bpy.data.objects.new('c', c); col.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(alvo)-Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); c.lens = lente; c.shift_x = sx; c.shift_y = sy
    if orto: c.type = 'ORTHO'; c.ortho_scale = orto
    sc.camera = o; return c

# ---------- montagem ----------
if modo in ('anilha', 'prato'):   # peça solta, de frente
    g = anilha(False, 'centro') if modo == 'anilha' else prato()
    tx, tz = math.radians(F('tomba', 0)), math.radians(F('vira', 0))
    g.rotation_euler = (math.pi/2+tx, 0, tz)
    camera((0, -7, 0), (0, 0, 0), F('lente', 110))
    mundo('#efeaf6', F('mundo', .55))
    area('chave', (-3.2, -4.2, 4.2), (0, 0, 0), 2.4, F('chave', 420))
    area('enche', (4, -5, -1), (0, 0, 0), 4, F('enche', 90))
    area('contra1', (3.2, 1.6, 2.6), (0, 0, 0), 1.6, 260, '#b48cff')
    area('contra2', (-3.4, 1.4, -1.8), (0, 0, 0), 1.6, 160, '#b48cff')
elif modo == 'barra':   # a barra montada: anilha de um lado, prato do outro
    X = F('X', 1.95); D = F('D', 3.0)
    a = anilha(True, op.get('letras', 'topo')); a.rotation_euler = Euler((math.pi/2, 0, math.pi/2)); a.location = (-X, 0, 0)
    p = prato(); p.rotation_mode = 'QUATERNION'; p.rotation_quaternion = Euler((math.pi/2, 0, -math.pi/2)).to_quaternion() @ Euler((0, 0, math.radians(F('giro', 0)))).to_quaternion(); p.location = (X, 0, 0)
    g, cil = barra(-X-.55, X+.55)
    for s in (-1, 1):
        a0, a1 = sorted((s*(X-.10), s*(X+.62))); cil('luva', .108, a0, a1, 'aco2')
        a0, a1 = sorted((s*(X-.30), s*(X-.24)));
        a0, a1 = sorted((s*(X-.235), s*(X-.165))); cil('gola', .165, a0, a1, 'aco', .016)
    camera((0, -D, F('altura', .15)), (0, 0, F('mira', 0)), F('lente', 20))
    mundo('#e9e3f4', F('mundo', .5))
    area('chave', (-X*.8, -D*1.05, 4.2), (-X, 0, 0), 2.6, F('chave', 420))
    area('chave2', (X*.55, -D*1.0, 3.8), (X, 0, 0), 2.4, F('chave2', 330))
    area('contra1', (-X-2.4, 1.6, 2.2), (-X, 0, 0), 1.6, F('contra', 120), '#e8dcff')
    area('contra2', (X+2.4, 1.6, 2.2), (X, 0, 0), 1.6, F('contra', 120), '#e8dcff')
    area('faixa', (0, -2.6, 3.4), (0, 0, 0), 5, F('faixa', 90), tamy=.5)

elif modo in ('close-treino', 'close-dieta'):
    from mathutils import Matrix
    def foco(c, alvo, f):
        c.dof.use_dof = True; e = bpy.data.objects.new('foco', None); col.objects.link(e); e.location = alvo; c.dof.focus_object = e; c.dof.aperture_fstop = f
    if modo == 'close-treino':
        X = 0
        a = anilha(True, 'topo'); a.rotation_euler = Euler((math.pi/2, 0, math.pi/2)); a.location = (0, 0, 0)
        for k, e in enumerate((1, 1, .8)):   # mais anilhas atrás
            b_ = anilha(True, 'nada'); b_.rotation_euler = Euler((math.pi/2, 0, math.pi/2)); b_.location = (-.33*(k+1), 0, 0); b_.scale = (e, e, 1)
        g, cil = barra(-2.4, 9)
        cil('luva', .108, -2.4, .16, 'aco2'); cil('gola', .165, .165, .235, 'aco', .016)
        c = camera((F('px', 1.9), F('py', -2.5), F('pz', .55)), (F('ax', .1), F('ay', .05), F('az', .22)), F('lente', 48)); foco(c, (.15, -.1, .45), F('f', .05))
        mundo('#3a2a5c', F('mundo', .5))
        area('chave', (3.0, -2.2, 3.4), (0, 0, 0), 1.6, F('chave', 260)); area('faixa', (2.6, -3.2, -.4), (0, 0, 0), .5, 70, tamy=3)
        area('contra', (-2.4, 1.0, 2.6), (-.3, 0, .4), 1.6, F('contra', 240), '#c9a6ff')
    else:
        p = prato()
        c = camera((F('px', .25), F('py', -2.35), F('pz', 2.35)), (F('ax', .0), F('ay', -.02), .08), F('lente', 58)); foco(c, (F('fx', -.1), F('fy', -.12), .2), F('f', .09))
        mundo('#f1ecf6', F('mundo', .5))
        area('janela', (-3.2, 2.4, 3.0), (0, 0, 0), 2.2, F('chave', 260)); area('enche', (3, -2.4, 2.6), (0, 0, 0), 3, F('enche', 60))
        if 'mesa' in op:
            bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, -.032)); bpy.context.object.data.materials.append(mat('mesa', op['mesa'], .55))
elif modo == 'fone':
    def ret(w, h, r, n=14):
        P = []
        for cx, cy_, a0 in ((w/2-r, h/2-r, 0), (-w/2+r, h/2-r, 90), (-w/2+r, -h/2+r, 180), (w/2-r, -h/2+r, 270)):
            for i in range(n+1):
                a = math.radians(a0+90*i/n)
                # canto contínuo, como nos celulares atuais
                c, s_ = math.cos(a), math.sin(a); k = 1.0
                P.append((cx+r*math.copysign(abs(c)**k, c), cy_+r*math.copysign(abs(s_)**k, s_)))
        return P
    g = vazio('fone'); W_, H_, E_ = 1.0, 2.085, .112
    M['corpo'] = mat('corpo', op.get('corpo', '#2a2530'), .26, metal=1)
    M['preto'] = mat('preto', '#050407', .08, casaco=1, casaco_rug=.03)
    def placa(nome, w, h, r, z0, z1, m, ch=.0):
        P = ret(w, h, r); n = len(P)
        cs = bpy.data.curves.new(nome, 'CURVE'); cs.dimensions = '2D'; cs.fill_mode = 'BOTH'; cs.extrude = (z1-z0)/2-ch; cs.bevel_depth = ch; cs.bevel_resolution = 5; cs.offset = -ch
        sp = cs.splines.new('POLY'); sp.points.add(n-1); sp.use_cyclic_u = True
        for q, (x, y) in zip(sp.points, P): q.co = (x, y, 0, 1)
        o = obj(nome, cs, g, m); o.location = (0, 0, (z0+z1)/2); return o
    placa('corpo', W_, H_, .165, -E_/2, E_/2, 'corpo', .028)
    placa('vidro', W_-.034, H_-.034, .150, E_/2-.004, E_/2+.004, 'preto', .0035)
    sw, sh = W_-.082, (W_-.082)*844/390
    P = ret(sw, sh, .126); me = bpy.data.meshes.new('tela'); me.from_pydata([(x, y, 0) for x, y in P], [], [tuple(range(len(P)))]); me.update()
    uv = me.uv_layers.new(name='uv')
    for lo in me.loops:
        x, y = P[lo.vertex_index]; uv.data[lo.index].uv = (x/sw+.5, y/sh+.5)
    M['tela'] = mat('tela', '#000000', .12, casaco=1, casaco_rug=.02, spec=.3); n = M['tela'].node_tree; b = n.nodes['Principled BSDF']
    im = n.nodes.new('ShaderNodeTexImage'); im.image = bpy.data.images.load(op['tela']); n.links.new(im.outputs[0], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = F('brilho', 1.0)
    o = obj('tela', me, g, 'tela'); o.location = (0, 0, E_/2+.0052)
    i_ = placa('ilha', .262, .076, .0379, E_/2+.0058, E_/2+.0070, 'preto'); i_.location.y = sh/2-.080
    for y, h, lado in ((.50, .19, -1), (.24, .19, -1), (.72, .10, -1), (.36, .30, 1)):
        bpy.ops.mesh.primitive_cube_add(size=1); c = bpy.context.object; c.parent = g; c.scale = (.022, h, .034); c.location = (lado*(W_/2+.004), y, 0); c.data.materials.append(M['corpo'])
        bv = c.modifiers.new('b', 'BEVEL'); bv.width = .006; bv.segments = 3
    g.rotation_mode = 'QUATERNION'
    g.rotation_quaternion = Euler((0, 0, math.radians(F('ang', 0)))).to_quaternion() @ Euler((math.pi/2+math.radians(F('inc', 0)), 0, 0)).to_quaternion()
    camera((0, -9, F('cz', 0)), (0, 0, F('cz', 0)), F('lente', 110))
    mundo('#cdbdf0', F('mundo', .5))
    area('chave', (-3.4, -4.4, 4.4), (0, 0, .4), 1.8, 260, tamy=4)
    area('borda1', (3.6, 1.2, 1.4), (0, 0, .2), 1.4, 420, '#ffffff', tamy=4)
    area('borda2', (-3.8, 1.0, .6), (0, 0, .2), 1.4, 300, '#c9a6ff', tamy=4)

# ---------- render ----------
sc.render.engine = 'CYCLES'; cy = sc.cycles
cy.device = 'CPU'; cy.samples = SPP; cy.use_adaptive_sampling = True; cy.adaptive_threshold = .02
cy.use_denoising = True
try: cy.denoiser = 'OPENIMAGEDENOISE'
except Exception as ex: print('denoise', ex)
cy.max_bounces = 8; cy.diffuse_bounces = 4; cy.glossy_bounces = 4; cy.transmission_bounces = 4; cy.sample_clamp_indirect = 6
sc.render.film_transparent = op.get('fundo') is None
if 'x0' in op:
    sc.render.use_border = sc.render.use_crop_to_border = True
    sc.render.border_min_x, sc.render.border_max_x = F('x0', 0), F('x1', 1); sc.render.border_min_y, sc.render.border_max_y = F('y0', 0), F('y1', 1)
sc.render.resolution_x, sc.render.resolution_y = W, H; sc.render.resolution_percentage = 100
sc.view_settings.view_transform = op.get('vista', 'Standard'); sc.view_settings.look = 'None'
sc.view_settings.exposure = F('exp', 0)
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'
sc.render.threads_mode = 'FIXED'; sc.render.threads = int(F('threads', 4))
sc.render.filepath = saida
bpy.ops.render.render(write_still=True)
print('OK', saida)
