# SPDX-License-Identifier: GPL-3.0-or-later
"""The two 8-bit pictures of each realistic landscape, from what mountains.py and forest.py write.

Run:  python pack.py <folder with the .npy files> <render_studio/landscapes>

``<kind>_colour.webp``: the colour of things (sRGB) with the sky transparent. ``<kind>_shape.webp``, half the size: the normal in RGB and the
distance in the alpha (a logarithm, from 100 m to 100 km), without loss. studio_scene.py lights them. (As PNG they made the extension larger than the 5 MB the official catalog takes.)
"""
import os, sys
import numpy as np
from PIL import Image
for k,g in (('mountains_real',1.15),('forest_real',1.75)):
    o=np.load(os.path.join(sys.argv[1], k+'.npy')); a=o[...,3:4].copy(); o0=o[...,3].copy()
    rgb=np.clip(o[...,:3]*g,0,1); s=np.where(rgb<=.0031308,rgb*12.92,1.055*rgb**(1/2.4)-.055)
    for i in range(1,len(a)): a[i]=np.maximum(a[i],a[i-1])       # solid under the skyline
    # bleed the colour into the transparent part, so no dark rim at the edges
    m=(o0>.02); up=np.cumsum(m,0)==0
    for arr in (s,o[...,4:7],o[...,7:8]):
        for i in range(len(arr)-2,-1,-1): b=~m[i]&up[i]; arr[i][b]=arr[i+1][b]
        for i in range(1,len(arr)): b=~m[i]&~up[i]; arr[i][b]=arr[i-1][b]
    u8=lambda x:(np.clip(x,0,1)*255+.5).astype(np.uint8)
    d=np.log(np.maximum(o[...,7:8],100)/100)/np.log(1000)
    Image.fromarray(u8(np.concatenate([s,a],-1))).save(os.path.join(sys.argv[2], k+'_colour.webp'), quality=94, alpha_quality=100, method=6, exact=True)
    q=np.concatenate([o[...,4:7]*.5+.5,d],-1); q=q[:len(q)//2*2]; q=q.reshape(len(q)//2,2,-1,2,4).mean((1,3))
    Image.fromarray(u8(q)).save(os.path.join(sys.argv[2], k+'_shape.webp'), lossless=True, quality=100, method=6, exact=True)
