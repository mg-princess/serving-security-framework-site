"""Extract text shapes (absolute EMU box, rotation, body/paragraph/run style) from one slide. Read-only."""
import sys, zipfile, re, json
import xml.etree.ElementTree as ET
A='{http://schemas.openxmlformats.org/drawingml/2006/main}'
P='{http://schemas.openxmlformats.org/presentationml/2006/main}'
path, slide = sys.argv[1], sys.argv[2]
z = zipfile.ZipFile(path)
root = ET.fromstring(z.read('ppt/slides/' + slide))
def xfrm_of(el):
    for tag in (P+'spPr', P+'grpSpPr'):
        sp = el.find(tag)
        if sp is not None:
            x = sp.find(A+'xfrm')
            if x is not None: return x
    return None
def color(rpr):
    if rpr is None: return None
    sf = rpr.find(A+'solidFill')
    if sf is None: return None
    c = sf.find(A+'srgbClr')
    if c is not None: return '#'+c.get('val')
    c = sf.find(A+'schemeClr')
    return 'scheme:'+c.get('val') if c is not None else None
out = []
def walk(el, tf):
    for ch in el:
        if ch.tag == P+'grpSp':
            x = xfrm_of(ch); off=x.find(A+'off'); ext=x.find(A+'ext'); co=x.find(A+'chOff'); ce=x.find(A+'chExt')
            ox,oy,cx,cy = int(off.get('x')),int(off.get('y')),int(ext.get('cx')),int(ext.get('cy'))
            chx,chy,chcx,chcy = int(co.get('x')),int(co.get('y')),int(ce.get('cx')) or 1,int(ce.get('cy')) or 1
            sx,sy = cx/chcx, cy/chcy
            def child(px,py,tf=tf,ox=ox,oy=oy,chx=chx,chy=chy,sx=sx,sy=sy): return tf(ox+(px-chx)*sx, oy+(py-chy)*sy)
            def scale(w,h,tf=tf,sx=sx,sy=sy,ox=ox,oy=oy,chx=chx,chy=chy):
                x0,y0=child(0,0); x1,y1=child(w,h); return x1-x0,y1-y0
            walk(ch, child)
        elif ch.tag == P+'sp':
            tx = ch.find(P+'txBody')
            if tx is None: continue
            text = ''.join(t.text or '' for t in tx.iter(A+'t'))
            if not re.search(r'[가-힣]', text): continue
            x = xfrm_of(ch)
            if x is None: continue
            off=x.find(A+'off'); ext=x.find(A+'ext')
            x0,y0 = tf(int(off.get('x')),int(off.get('y')))
            x1,y1 = tf(int(off.get('x'))+int(ext.get('cx')),int(off.get('y'))+int(ext.get('cy')))
            bp = tx.find(A+'bodyPr')
            body = {k: bp.get(k) for k in ('anchor','lIns','tIns','rIns','bIns','wrap','vert','rot')} if bp is not None else {}
            body['autofit'] = 'norm' if bp is not None and bp.find(A+'normAutofit') is not None else ('shape' if bp is not None and bp.find(A+'spAutoFit') is not None else None)
            na = bp.find(A+'normAutofit') if bp is not None else None
            if na is not None:
                body['fontScale'] = na.get('fontScale'); body['lnSpcReduction'] = na.get('lnSpcReduction')
            fill = None
            spPr = ch.find(P+'spPr')
            if spPr is not None and spPr.find(A+'solidFill') is not None: fill = color(spPr)
            paras=[]
            for p in tx.findall(A+'p'):
                ppr = p.find(A+'pPr'); algn = ppr.get('algn') if ppr is not None else None
                lnspc = None
                if ppr is not None and ppr.find(A+'lnSpc') is not None:
                    pct = ppr.find(A+'lnSpc').find(A+'spcPct'); pts = ppr.find(A+'lnSpc').find(A+'spcPts')
                    lnspc = ('pct', pct.get('val')) if pct is not None else (('pts', pts.get('val')) if pts is not None else None)
                runs=[]
                for r in p:
                    if r.tag == A+'r':
                        rpr = r.find(A+'rPr'); t = r.find(A+'t').text or ''
                        runs.append({'t':t,'sz':rpr.get('sz') if rpr is not None else None,'b':rpr.get('b') if rpr is not None else None,'color':color(rpr),
                                     'font':(rpr.find(A+'latin').get('typeface') if rpr is not None and rpr.find(A+'latin') is not None else None)})
                    elif r.tag == A+'br': runs.append({'br':True})
                endp = p.find(A+'endParaRPr')
                paras.append({'algn':algn,'lnSpc':lnspc,'runs':runs,'endsz':endp.get('sz') if endp is not None else None})
            name = ch.find(P+'nvSpPr/'+P+'cNvPr').get('name')
            out.append({'name':name,'box':[round(x0),round(y0),round(x1-x0),round(y1-y0)],'rot':x.get('rot'),'body':body,'fill':fill,'paras':paras,'text':text})
walk(root.find(P+'cSld/'+P+'spTree'), lambda x,y:(x,y))
json.dump(out, sys.stdout, ensure_ascii=False, indent=0)
