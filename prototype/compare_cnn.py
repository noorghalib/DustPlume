"""Train a tiny dilated RGB convolution + ReLU + 1x1 dust head; compare on labeled dates."""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
import json
from time import perf_counter
from statistics import median

import numpy as np
from PIL import Image, ImageFilter
from dust_model import ROOT, HERE, MODEL, read_scene, classify, fit
from scene_check import PATCHES

OUT = HERE / "cnn_comparison"


def patches(padded, y, x):
    # Every output pixel shares the same learned 3x3 filters, dilation 2.
    return (np.concatenate([padded[y+i, x+j] for i in (0, 2, 4)
                            for j in (0, 2, 4)], axis=-1).astype("float32") - 150) / 50


def train(samples):
    rng = np.random.default_rng(17)
    groups = [np.concatenate([x[y == k] for x,y in samples]) for k in (0,1)]
    w = rng.normal(0, .15, (27, 12)).astype("float32")
    params = [w, np.zeros(12,"f"), rng.normal(0,.2,12).astype("f"), np.zeros(1,"f")]
    w,b,v,c = params
    m = [np.zeros_like(a) for a in params]
    s = [np.zeros_like(a) for a in params]
    labels = np.repeat([0.,1.],128).astype("f")
    for step in range(1,601):
        batch = np.concatenate([g[rng.integers(len(g),size=128)] for g in groups])
        h = np.maximum(batch@w+b,0)
        logits = np.clip(h@v+c,-30,30)
        error = (1/(1+np.exp(-logits))-labels)/len(labels)
        hidden = (error[:,None]*v)*(h>0)
        grads = [batch.T@hidden, hidden.sum(0), h.T@error, error.sum(keepdims=True)]
        for p,a,z,g in zip(params,m,s,grads):
            a *= .9; a += .1*g
            z *= .999; z += .001*g*g
            p -= .003*(a/(1-.9**step))/(np.sqrt(z/(1-.999**step))+1e-8)
    return params


def cnn(x, params):
    w,b,v,c = params
    return (np.maximum(x@w+b,0)@v+c>0).astype("uint8")


def padded(image):
    return np.pad(np.asarray(image), ((2,2),(2,2),(0,0)), mode="edge")


def score(y,p):
    return np.bincount(2*y+p,minlength=4).tolist()  # TN, FP, FN, TP


def main():
    OUT.mkdir(exist_ok=True)
    rows=[json.loads(l) for l in (ROOT/"imagery_manifest.jsonl").read_text().splitlines()]
    data=[]
    for r in rows:
        if r["split"]!="development" or not r.get("mask") or r["quality"]!="candidate": continue
        image,features,valid=read_scene(ROOT/r["file"])
        with Image.open(ROOT/r["mask"]) as im: labels=np.array(im)
        y,x=np.where(valid & (labels!=255))
        data.append((r["date"],features[y,x],patches(padded(image),y,x),labels[y,x]))
    def models(items):
        return (fit([(f,y) for _,f,_,y in items]),train([(x,y) for _,_,x,y in items]))
    folds={}
    for i,(day,f,x,y) in enumerate(data):
        bm,cm=models(data[:i]+data[i+1:])
        folds[day]=[score(y,classify(f,bm)),score(y,cnn(x,cm))]
    _,cm=models(data)
    np.savez(OUT/"cnn.npz",w=cm[0],b=cm[1],v=cm[2],c=cm[3])
    with np.load(MODEL) as saved: bm=(saved["scale"],saved["centers"])
    external=[]
    for day,kind,(l,t,r,b) in PATCHES:
        if kind=="cloud edge": continue  # cloud-obscured ground has no binary target
        im,f,valid=read_scene(ROOT/"satellite_images"/f"Iraq_Aqua_{day}.png")
        y,x=np.where(valid[t:b+1,l:r+1]); y+=t; x+=l
        truth=np.full(len(x),int(kind=="thin dust"),dtype="uint8")
        external.append([day,kind,score(truth,classify(f[y,x],bm)),score(truth,cnn(patches(padded(im),y,x),cm))])
    times=[[],[]]
    path=ROOT/"satellite_images/Iraq_Aqua_2022-05-06.png"
    for rep in range(6):
        for k in ([0,1] if rep%2==0 else [1,0]):
            start=perf_counter()
            im,f,valid=read_scene(path)
            if k==0: mask=classify(f,bm)
            else:
                p=padded(im)
                mask=np.empty(valid.shape,dtype="uint8")
                for top in range(0,im.height,24):
                    y=np.arange(top,min(top+24,im.height))[:,None]
                    mask[top:top+len(y)]=cnn(patches(p,y,np.arange(im.width)[None,:]),cm)
            rgb=f[:,:,:3]; low=rgb.min(2); spread=np.ptp(rgb,axis=2)
            bright=(low>=185)&(spread<=38)&valid
            near=np.asarray(Image.fromarray(bright.astype("uint8")).filter(ImageFilter.MaxFilter(7)))>0
            mask[bright|(near&(low>=146)&(spread<=52))]=2
            mask[~valid]=255
            if rep: times[k].append(perf_counter()-start)
    result=dict(model_order=["existing","cnn"],count_order=["TN","FP","FN","TP"],
                leave_one_scene_out=folds, reviewed_2023=external,
                windows_seconds=times,median_seconds=list(map(median,times)))
    (OUT/"results.json").write_text(json.dumps(result,indent=2))
    print("Cross validation:",np.sum(list(folds.values()),axis=0))
    print("2023:",np.sum([r[2:] for r in external],axis=0))
    print("Time:",result["median_seconds"])


if __name__=="__main__": main()
