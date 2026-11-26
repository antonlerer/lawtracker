"""Токены в OKLCH + измерение контраста WCAG для пар, которые реально рисуются."""
import math
def oklch_to_srgb(L,C,h):
    a=C*math.cos(math.radians(h)); b=C*math.sin(math.radians(h))
    l_=L+0.3963377774*a+0.2158037573*b; m_=L-0.1055613458*a-0.0638541728*b; s_=L-0.0894841775*a-1.2914855480*b
    l,m,s=l_**3,m_**3,s_**3
    r=4.0767416621*l-3.3077115913*m+0.2309699292*s; g=-1.2684380046*l+2.6097574011*m-0.3413193965*s; bl=-0.0041960863*l-0.7034186147*m+1.7076147010*s
    return [max(0,min(1,x)) for x in (r,g,bl)], not all(-0.001<=x<=1.001 for x in (r,g,bl))
def lin(c): return c  # already linear
def lum(L,C,h):
    (r,g,b),_=oklch_to_srgb(L,C,h); return 0.2126*r+0.7152*g+0.0722*b
def contrast(c1,c2):
    a,b=lum(*c1),lum(*c2); a,b=max(a,b),min(a,b); return (a+0.05)/(b+0.05)
def css(c): 
    L,C,h=c[:3]; al=f" / {c[3]}" if len(c)>3 else ""; return f"oklch({L} {C} {h}{al})"
def gamut(c): return oklch_to_srgb(*c[:3])[1]
