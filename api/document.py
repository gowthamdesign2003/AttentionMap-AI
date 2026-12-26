"""Prepare a stable document and map DOM boxes into the captured pixel space."""

import re
from io import BytesIO

from PIL import Image
from playwright.async_api import Error as BrowserError

from .runtime import COMPACT


class IncompletePage(ValueError):
    pass


REJECT = re.compile(
    r"^(?:reject(?: all)?|decline(?: all)?|deny all|refuse all)(?: (?:optional |non-essential )?cookies)?$|^(?:use |allow |accept )?(?:only necessary|necessary only|essential only|strictly necessary only)(?: cookies)?$|^continue without accepting$",
    re.IGNORECASE,
)


async def dismiss(page):
    for frame in page.frames:
        try:
            buttons = frame.locator(
                "button,[role=button],a,input[type=button],input[type=submit]"
            )
            for candidate in (
                buttons.filter(has_text=REJECT),
                frame.get_by_role("button", name=REJECT),
            ):
                for i in range(min(4, await candidate.count())):
                    el = candidate.nth(i)
                    if await el.is_visible() and await el.evaluate(
                        """el=>{
                        for(let p=el;p&&p!==document.body;p=p.parentElement||p.getRootNode().host){
                            if(/cookie|consent|privacy|gdpr|iubenda|tracking/i.test([p.id,p.className,p.innerText?.slice(0,2000)].join(' ')))return true
                        }
                        return window!==window.top && /cookies|consent/i.test(document.body.innerText)
                    }""",
                        timeout=600,
                    ):
                        await el.click(timeout=1300)
                        await page.wait_for_timeout(300)
                        return True
        except BrowserError:
            continue
    return False


SIZE = """()=>[Math.max(document.documentElement.scrollWidth,document.body.scrollWidth,innerWidth),
Math.max(document.documentElement.scrollHeight,document.body.scrollHeight,innerHeight),innerHeight]"""
EXTRACT = """([width,height])=>{
 const out=[],counts=new Map(),media=[]
 function backdrop(el){
   let bg=null
   for(let node=el;node;node=node.parentElement){
     const css=getComputedStyle(node)
     if(css.opacity!=='1'||css.mixBlendMode!=='normal'||css.filter!=='none')return null
     if(bg)continue
     if(css.backgroundImage!=='none')return null
     if(css.backgroundColor.startsWith('rgb(')) bg=css.backgroundColor
     else if(css.backgroundColor!=='rgba(0, 0, 0, 0)')return null
   }
   return bg||'rgb(255, 255, 255)'
 }
 for(const el of document.querySelectorAll('h1,h2,h3,h4,h5,h6,p,a,button,[role=button],input,img,video,li,figcaption,summary,label,small,[role=heading]')){
   if(!el.checkVisibility({opacityProperty:true,visibilityProperty:true}))continue
   const r=el.getBoundingClientRect(), x=Math.max(0,r.left+scrollX), y=Math.max(0,r.top+scrollY)
   const w=Math.min(width,r.right+scrollX)-x,h=Math.min(height,r.bottom+scrollY)-y
   if(w<4||h<4)continue
   const text=(el.innerText?.trim()||el.alt||el.getAttribute('aria-label')||el.placeholder||el.title||'').trim().slice(0,140)
   if(!text&&!(el.matches('img,video')&&w*h>=1600&&media.length<100)||el.matches('li')&&el.querySelector('a,p,button'))continue
   const section=Math.floor(y/innerHeight),count=counts.get(section)||0
   if(count>=100)continue
   if(text)counts.set(section,count+1)
   const css=getComputedStyle(el)
   const style={size:parseFloat(css.fontSize),weight:parseFloat(css.fontWeight)||400,
     color:css.color,background:backdrop(el),padding:[css.paddingTop,css.paddingRight,css.paddingBottom,css.paddingLeft].map(parseFloat),
     heading:el.matches('h1,h2,h3,h4,h5,h6,[role=heading]'),
     action:el.matches('button,[role=button],input[type=submit],input[type=button]')||
       (el.matches('a')&&parseFloat(css.paddingTop)>3&&(css.backgroundColor!=='rgba(0, 0, 0, 0)'||parseFloat(css.borderTopWidth)>0))}
   const item={text,style,tag:el.tagName.toLowerCase(),box:[x/width,y/height,w/width,h/height]}
   if(text)out.push(item)
   else media.push(item)
 }
 return out.length?out.concat(media):[]
}"""


def bounded(size):
    width, height, viewport = size
    if (
        height > 32000
        or width > 4096
        or width * height > 40000000
        or height > viewport * 40
    ):
        raise IncompletePage(
            "Page exceeds the capture limit. No partial report was saved."
        )
    return size


async def settled_size(page):
    # Sticky headers can change the page height between the footer and the top.
    # Require three matching samples at the capture position, within two seconds.
    previous = None
    matches = 0
    for _ in range(10):
        await page.wait_for_timeout(200)
        size = bounded(await page.evaluate(SIZE))
        if await page.evaluate("()=>scrollY") != 0:
            await page.evaluate("()=>scrollTo(0,0)")
            previous = None
            continue
        matches = matches + 1 if size == previous else 1
        if matches == 3:
            return size
        previous = size
    return None


async def strip_capture(page, size):
    """Encode consecutive lossless strips without a full-height Chromium surface."""
    import struct
    import zlib

    width, height, vh = size
    output = BytesIO()
    output.write(b"\x89PNG\r\n\x1a\n")

    def chunk(tag, payload):
        output.write(struct.pack(">I", len(payload)))
        output.write(tag)
        output.write(payload)
        output.write(struct.pack(">I", zlib.crc32(tag + payload)))

    chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    compressor = zlib.compressobj(1)
    # Bound transient PNG, decoded RGB and Playwright transport buffers.
    strip = min(vh, max(1, 720_000 // width))
    for y in range(0, height, strip):
        h = min(strip, height - y)
        data = await page.screenshot(
            full_page=True,
            clip={"x": 0, "y": y, "width": width, "height": h},
            animations="disabled",
            scale="css",
            timeout=25000,
        )
        with Image.open(BytesIO(data)) as tile:
            if tile.size != (width, h):
                raise IncompletePage("Page dimensions changed during capture.")
            pixels = tile.tobytes() if tile.mode == "RGB" else tile.convert("RGB").tobytes()
        del data
        for start in range(0, len(pixels), 3 * width):
            encoded = compressor.compress(b"\0" + pixels[start : start + 3 * width])
            if encoded:
                chunk(b"IDAT", encoded)
        del pixels
    chunk(b"IDAT", compressor.flush())
    chunk(b"IEND", b"")
    return output.getvalue()


async def snapshot(page, *, evidence_only=False):
    await dismiss(page)
    await page.evaluate("""()=>{
        document.documentElement.style.setProperty('scroll-behavior','auto','important')
        document.documentElement.style.setProperty('scroll-snap-type','none','important')
        for(const img of document.images) if(img.loading==='lazy')img.loading='eager'
        scrollTo(0,0)
    }""")
    if evidence_only:
        # SEO checks need rendered text and metadata, not a screenshot-sized layout.
        for fraction in (0.25, 0.5, 0.75, 1, 0):
            await page.evaluate(
                "n=>scrollTo(0,document.documentElement.scrollHeight*n)", fraction
            )
            await page.wait_for_timeout(250)
        await dismiss(page)
        return None
    for attempt in range(2):
        # Walk overlapping viewports, including any content added at the bottom.
        for step in range(80):
            _, height, vh = bounded(await page.evaluate(SIZE))
            y = await page.evaluate("()=>scrollY")
            if y + vh >= height - 1:
                await page.wait_for_timeout(700)
                if await dismiss(page):
                    continue
                if bounded(await page.evaluate(SIZE))[1] <= y + vh + 1:
                    break
            await page.evaluate("()=>scrollBy(0,Math.ceil(innerHeight*.8))")
            await page.wait_for_timeout(220)
            if step == 2:
                await dismiss(page)
        else:
            raise IncompletePage("Page kept scrolling or could not reach the footer.")
        await page.evaluate("""async compact=>{
           // Chromium decodes visible tiles on paint. Avoid pinning the whole
           // document's decoded images in memory on a small server.
           const ready = i => !compact ? i.decode() : i.complete ? null :
             new Promise(resolve=>{
               i.addEventListener('load',resolve,{once:true})
               i.addEventListener('error',resolve,{once:true})
             })
           await Promise.race([Promise.allSettled([document.fonts.ready,...Array.from(document.images,ready)]),new Promise(r=>setTimeout(r,3500))])
           scrollTo(0,0)
        }""", COMPACT)
        await dismiss(page)
        size = await settled_size(page)
        if size is None:
            continue
        elements = await page.evaluate(EXTRACT, size[:2])
        shot = (
            await strip_capture(page, size)
            if COMPACT
            else await page.screenshot(
                full_page=True, animations="disabled", scale="css", timeout=16000
            )
        )
        with Image.open(BytesIO(shot)) as image:
            if list(image.size) != size[:2] or await page.evaluate(SIZE) != size:
                continue
        if not elements:
            raise IncompletePage("No readable content found on this page.")
        return shot, elements, size[2]
    raise IncompletePage("Page layout changed during capture. Please retry.")
