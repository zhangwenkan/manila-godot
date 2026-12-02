"""Local soft matting for the recorded Carmen curl gaps and scenery remnants."""

import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import sparse
from scipy.sparse.linalg import spsolve


BASE = Path(__file__).resolve().parent
SOURCE = BASE / "portrait-a/frame-16.png"
OUTPUT = BASE / "hair-alternative-v3"

REGIONS = [
    ("upper_curl_gap", [(234,190),(241,182),(251,177),(268,173),(258,182),
                        (256,188),(255,196),(256,203),(259,212),(247,211),(238,207),(232,200)], 1),
    ("small_curl_gap", [(209,239),(216,236),(226,235),(228,237),(219,240),(211,243)], 1),
    ("middle_curl_gap", [(165,278),(171,270),(178,265),(186,267),(191,270),
                         (201,273),(204,276),(191,278),(180,283),(171,288),(164,287)], 1),
    ("lower_curl_gap", [(174,315),(181,308),(191,305),(204,305),(199,312),
                        (196,322),(196,330),(186,330),(179,325),(174,320)], 1),
    ("outer_scenery_patch", [(160,242),(168,230),(181,221),(196,216),(207,209),
                             (213,206),(217,210),(223,220),(213,222),(204,227),(200,233),
                             (198,239),(185,240),(174,243),(161,248)], 1),
    ("upper_scenery_tip", [(254,154),(259,151),(265,151),(270,155),(271,159),(254,159)], 1),
    ("upper_inner_background_tip", [(262,174),(268,173),(268,174),(265,177),
                                     (262,179),(260,181),(259,181),(260,178)], 0),
    ("middle_exterior_triangle", [(153,288),(157,291),(161,294),(161,297),
                                   (157,300),(154,304),(151,305),(151,297)], 1),
    ("lower_hook_cavity", [(160,352),(164,350),(173,354),(181,355),(187,354),
                            (193,352),(193,357),(190,360),(185,363),(179,366),
                            (173,368),(165,367),(159,365),(156,362),(157,357)], 1),
    ("lower_hook_tip_gap", [(161,349),(163,349),(165,351),(164,354),
                             (160,354),(160,352)], 0),
    ("lower_hook_exterior", [(140,331),(150,330),(153,337),(158,343),(163,347),
                              (162,350),(158,348),(155,348),(150,353),(150,359),
                              (151,365),(153,371),(156,377),(158,381),(154,383),
                              (149,377),(142,369),(138,360),(137,348)], 1),
]

HOOK_CORE = [(157,351),(158,350),(158,353),(156,356),(154,360),(155,365),
             (158,369),(162,371),(169,371),(176,368),(184,365),(192,361),
             (196,357),(197,360),(190,364),(183,367),(176,370),(169,374),
             (163,375),(158,376),(155,372),(153,369),(152,364),(152,359),(154,355)]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def local_matte(rgb, polygon, protected, erosion):
    """Closed-form alpha within a narrow manually located boundary band."""
    core = cv2.erode(polygon, np.ones((3,3),np.uint8), iterations=erosion)
    support = cv2.dilate(polygon, np.ones((3,3),np.uint8), iterations=2)
    support[protected > 0] = 0
    core[protected > 0] = 0
    ys, xs = np.where(support > 0)
    left, top, right, bottom = xs.min()-3, ys.min()-3, xs.max()+4, ys.max()+4
    colors = rgb[top:bottom,left:right].astype(np.float64) / 255
    known_background = core[top:bottom,left:right] > 0
    known_original = support[top:bottom,left:right] == 0
    height, width = colors.shape[:2]
    indices = np.arange(height*width).reshape(height,width)
    windows = np.lib.stride_tricks.sliding_window_view(indices,(3,3)).reshape(-1,9)
    pixels = colors.reshape(-1,3)[windows]
    centered = pixels - pixels.mean(axis=1,keepdims=True)
    covariance = np.einsum("nki,nkj->nij",centered,centered) / 9
    inverse = np.linalg.inv(covariance + np.eye(3)[None]*1e-5/9)
    affinities = (1 + np.einsum("nki,nij,nlj->nkl",centered,inverse,centered)) / 9
    values = np.eye(9)[None] - affinities
    rows = np.broadcast_to(windows[:,:,None],values.shape).ravel()
    columns = np.broadcast_to(windows[:,None,:],values.shape).ravel()
    laplacian = sparse.coo_matrix((values.ravel(),(rows,columns)),shape=(height*width,height*width)).tocsr()
    constrained = (known_background | known_original).ravel()
    alpha = spsolve(laplacian + sparse.diags(constrained.astype(float)*100),
                    known_background.ravel().astype(float)*100).reshape(height,width)
    alpha = np.clip(alpha,0,1)
    alpha[known_background] = 1
    alpha[known_original] = 0
    full = np.zeros(rgb.shape[:2],np.float64)
    full[top:bottom,left:right] = alpha
    return full, core, support


def refine(rgb):
    protected = np.zeros(rgb.shape[:2],np.uint8)
    for points, width in [
        ([(223,180),(219,190),(220,202),(228,212),(244,216),(253,217)],2),
        ([(231,169),(244,163),(258,161),(275,162)],2),
        ([(261,182),(260,193),(263,205)],2),
        ([(202,236),(206,230),(214,226),(224,226),(231,231)],2),
        ([(169,251),(180,247),(194,249),(210,256)],3),
        ([(160,262),(155,271),(159,282)],2),
        ([(168,298),(185,291),(211,293),(235,300)],2),
        ([(158,308),(159,323),(165,336),(177,345),(191,347),(201,344)],2),
    ]:
        cv2.polylines(protected,[np.asarray(points,np.int32)],False,1,width)
    for points in [
        [(167,249),(178,244),(191,244),(202,249),(212,255),(212,261),(196,255),(178,253)],
        [(163,299),(175,291),(193,287),(211,287),(231,295),(239,302),
         (235,309),(220,302),(204,299),(188,299),(177,304),(168,310)],
        HOOK_CORE,
    ]:
        cv2.fillPoly(protected,[np.asarray(points,np.int32)],1)

    valid = np.zeros(rgb.shape[:2],np.float64)
    valid[80:410,50:130] = 1
    valid[80:209,130:200] = 1
    valid[80:166,200:215] = 1
    valid[80:145,215:285] = 1
    smooth_weight = cv2.GaussianBlur(valid,(0,0),30)
    backdrop = cv2.GaussianBlur(rgb.astype(float)*valid[:,:,None],(0,0),30)
    backdrop /= np.maximum(smooth_weight[:,:,None],1e-12)

    result = rgb.astype(float).copy()
    combined_alpha = np.zeros(rgb.shape[:2],float)
    combined_support = np.zeros(rgb.shape[:2],np.uint8)
    records = []
    for name, points, erosion in REGIONS:
        polygon = np.zeros(rgb.shape[:2],np.uint8)
        cv2.fillPoly(polygon,[np.asarray(points,np.int32)],1)
        alpha, core, support = local_matte(rgb,polygon,protected,erosion)
        if name in {"outer_scenery_patch", "upper_scenery_tip",
                    "middle_exterior_triangle", "lower_hook_exterior"}:
            # Blend the continuation into definite pink exterior background.
            # The hair boundary still uses the narrow closed-form matte above.
            channels = rgb.astype(np.int16)
            pink_background = ((channels[:,:,2] >= channels[:,:,1]-9)
                               & (channels[:,:,0]-channels[:,:,1] < 80)
                               & (channels[:,:,0] > 130) & (channels[:,:,1] > 80)
                               & (protected == 0))
            distance = cv2.distanceTransform((polygon == 0).astype(np.uint8),cv2.DIST_L2,5)
            extension = (distance < 12) & pink_background
            ramp = np.clip(1-distance/12,0,1)
            ramp = ramp*ramp*(3-2*ramp)
            alpha[extension] = np.maximum(alpha[extension],ramp[extension])
            support[extension] = 1
        combined_alpha = np.maximum(combined_alpha,alpha)
        combined_support |= support
        records.append({"region":name,"polygon":points,"background_seed_pixels":int(core.sum()),
                        "support_pixels":int(support.sum())})
    # Composite the union once so adjacent masks cannot restore stale scenery.
    result = rgb.astype(float)*(1-combined_alpha[:,:,None]) + backdrop*combined_alpha[:,:,None]
    result = np.uint8(np.clip(np.rint(result),0,255))
    result[combined_support == 0] = rgb[combined_support == 0]
    return result,combined_alpha,combined_support,protected,records


def main():
    OUTPUT.mkdir(exist_ok=True)
    source = Image.open(SOURCE).convert("RGB")
    rgb = np.asarray(source)
    result,alpha,support,protected,records = refine(rgb)
    cleaned = Image.fromarray(result)
    cleaned.save(OUTPUT / "clean-portrait.png")
    Image.fromarray(np.uint8(np.rint(alpha*255))).save(OUTPUT / "background-replacement-alpha.png")
    Image.fromarray(support*255).save(OUTPUT / "allowed-edit-mask.png")
    Image.fromarray(protected*255).save(OUTPUT / "protected-strands.png")
    crop = (60,0,580,390)
    closing = cleaned.crop(crop).resize((640,480),Image.Resampling.LANCZOS)
    closing.save(OUTPUT / "closing-candidate.png")
    canvas = Image.new("RGB",(1280,1520),"#25282c")
    canvas.paste(source,(0,22))
    canvas.paste(cleaned,(640,22))
    region = (130,140,290,390)
    canvas.paste(source.crop(region).resize((640,1000),Image.Resampling.LANCZOS),(0,520))
    canvas.paste(cleaned.crop(region).resize((640,1000),Image.Resampling.LANCZOS),(640,520))
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype("C:/Windows/Fonts/consola.ttf",15)
    draw.text((8,3),"Original",font=font,fill="white")
    draw.text((648,3),"Local soft matte candidate",font=font,fill="white")
    draw.text((8,502),"Original curl detail",font=font,fill="white")
    draw.text((648,502),"Localized cleanup detail",font=font,fill="white")
    canvas.save(OUTPUT / "before-after-1280.png")
    canvas.crop((0,502,1280,1520)).save(OUTPUT / "curl-detail-1280.png")
    checks = {}
    protection_statistics = {}
    for name, box in {"face":(340,105,500,255),"crown":(315,45,510,140),
                      "right_curls":(505,140,565,280),"shoulder_armor":(244,278,355,341)}.items():
        left,top,right,bottom=box
        checks[name]=bool(np.array_equal(rgb[top:bottom,left:right],result[top:bottom,left:right]))
        protection_statistics[name]={"box":list(box),"pixels":(right-left)*(bottom-top),
            "changed_pixels":int(np.any(rgb[top:bottom,left:right]!=result[top:bottom,left:right],axis=2).sum())}
    checks["outside_allowed_mask"]=bool(np.array_equal(rgb[support==0],result[support==0]))
    checks["protected_strands"]=bool(np.array_equal(rgb[protected>0],result[protected>0]))
    protection_statistics["protected_strands_and_highlights"]={"pixels":int(protected.sum()),
        "changed_pixels":int(np.any(rgb[protected>0]!=result[protected>0],axis=1).sum())}
    protection_statistics["outside_allowed_mask"]={"pixels":int((support==0).sum()),
        "changed_pixels":int(np.any(rgb[support==0]!=result[support==0],axis=1).sum())}
    hook = np.zeros(rgb.shape[:2],np.uint8)
    cv2.fillPoly(hook,[np.asarray(HOOK_CORE,np.int32)],1)
    checks["lower_hook_core"] = bool(np.array_equal(rgb[hook>0],result[hook>0]))
    protection_statistics["lower_hook_core"] = {"polygon":HOOK_CORE,"pixels":int(hook.sum()),
        "changed_pixels":int(np.any(rgb[hook>0]!=result[hook>0],axis=1).sum())}
    assert all(checks.values())
    status={"source_frame":str(SOURCE),"source_frame_sha256":digest(SOURCE),
            "method":"Eleven manually localized scenery regions, closed-form alpha blending in a 2-pixel outer transition band, protected curl ridges and lower-hook core, defocused original-scene replacement, and a 12-pixel transition restricted to definite exterior pink background",
            "provenance":"All preserved hair comes directly from selected A16. The prior hair-alternative candidate mistakenly treated the real lower hook as scenery. V2 restored the original hook. This v3 starts again from A16, adds the reviewed residual background triangles, and separately edits the cavity and exterior background. No hair pixels were copied from the opening or source image.",
            "limitations":"Local alpha blending, not full foreground-color decontamination. Core preservation is a measurable check and does not alone establish contour correctness.",
            "regions":records,"pixel_preservation_checks":checks,"protection_statistics":protection_statistics,
            "changed_pixels":int(np.any(rgb!=result,axis=2).sum()),"crop":list(crop),"resize":[640,480],
            "resampling":"Pillow Lanczos","closing_sha256":digest(OUTPUT / "closing-candidate.png"),
            "visual_acceptance":"pending"}
    (OUTPUT / "refinement.json").write_text(json.dumps(status,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(status,ensure_ascii=True))


if __name__ == "__main__":
    main()
