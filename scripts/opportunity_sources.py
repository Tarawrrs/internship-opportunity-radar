"""Employer-posted internships and direct public announcement lists."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import datetime as dt
import html
import json
from pathlib import Path
import re
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit

from job_sources import Batch, Posting, SOURCE_ERRORS, clean_html, date_value, fetch_text, public_url

ANCHOR = r"""<a\b[^>]*\bhref=["']([^"']+)["'][^>]*>(.*?)</a>"""
STRUCTURED = r"""<script\b[^>]*type=["']application/ld\+json["'][^>]*>(.*?)</script>"""
CAKE_PAYLOAD = r"""<script\b[^>]*id=["']__NEXT_DATA__["'][^>]*>(.*?)</script>"""
INTERNSHIP = re.compile(r"實習|見習|學生.{0,10}工讀|\bintern(?:ship)?\b", re.I)
RELEVANT = re.compile(
    r"分析|資料|數據|研究|策略|企劃|產品|專案|市場|行銷|營運|永續|電商|風險|財務|"
    r"\b(?:data|analysis|analyst|product|research|strategy|marketing|operations|market|finance|AI)\b", re.I)
FLEXIBLE_WORK = re.compile(
    r"彈性(?:排班|工時|工作時段)|(?:排班|工時|工作時數).{0,18}(?:可.{0,6}(?:協調|彈性|討論)|依課表)|"
    r"每[週周].{0,10}(?:[12](?:[–~～-][23])?|[一二兩])\s*(?:個)?(?:工作)?天|"
    r"每[週周].{0,8}(?:1[0-9]|20)(?!\d)\s*(?:小時|hr)|每月.{0,8}64\s*小時|"
    r"flexible (?:schedule|hours|working hours)|(?:1|2)(?:\s*[-–]\s*[23])?\s+(?:work(?:ing)? )?days (?:a|per) week", re.I)
STARTUPS = {"akohub", "bab", "funnow", "gliacloud", "myproguide-tw", "piccollage", "sudoresearch", "taiwanbar-cc"}
CAKE_URL = "https://www.cake.me/companies/"
YOURATOR_URL = "https://www.yourator.co/companies/"
TAIWANBAR = "taiwanbar-cc/jobs/quot-submissions-suspended-quot-2026-summer-internship-creative-and-project-management-depar-47a"

# Each pinned job still needs a live employer posting on every scan. Sources can
# use a different canonical slug, so use the URLs shown on the public job board.
CAKE_PINNED = (
    TAIWANBAR,
    "bab/jobs/goodmood.e-commerce.intern",
    "funnow/jobs/intern-ai-7d4",
    "PicCollage/jobs/product-testing-intern-ef2",
    "gliacloud/jobs/business-management-intern-ai-bd-focus",
    "akohub/jobs/ai-marketing-consultant-internship-program",
    "unme-design/jobs/podcast-intern-4f0",
    "myproguide-tw/jobs/tour-qc-intern-myproguide",
    "PicCollage/jobs/testing-amp-office-intern-ddd",
)
SUDO_PINNED = ("sudoresearch/jobs/46536", "sudoresearch/jobs/26012")
REVIEWED_POSTINGS = Path(__file__).with_name("reviewed_market_postings.json")
MARKET_NOTES = {
    TAIWANBAR: {
        "period": "預計 2027/1/4 到職 · 每週 15–20 小時、進辦 2 天 · 至少 3 個月",
        "note": "教育產品／電商營運。協助課程平台、蒐集成效資料及用 AI 改善流程，也有文案與素材工作。",
        "winter_status": "extends",
        "flexible_work": True,
    },
    "bab/jobs/goodmood.e-commerce.intern": {
        "period": "每週至少 2 天、每次至少 5 小時 · 起迄日請洽雇主",
        "note": "心理保健品牌。約七成是內容與活動企劃，包含短影音，另有電商營運和轉換追蹤。",
        "eligibility": "須提交影音剪輯或平面設計作品，並能配合實體排班。",
        "flexible_work": True,
    },
    "funnow/jobs/intern-ai-7d4": {
        "note": "生活服務平台。跨部門測試 AI 工作流程，追蹤使用成效並整理內部分析報告。",
    },
    "piccollage/jobs/product-testing-intern-ef2": {
        "period": "每週至少 4 天 · 至少 6 個月",
        "note": "國際創意工具的產品測試與品質評估。適合想試產品團隊的人，學期承諾較重。",
    },
    "gliacloud/jobs/business-management-intern-ai-bd-focus": {
        "application_url": "https://gliacloud.teamdoor.io/s/grexJ8Q1",
        "note": "AI 影音產品的市場及競品研究、AI 工作流程與國際業務支援。面談可確認分析和業務各占多少。",
        "eligibility": "公告要求英文能力，工時與最短實習期間需確認。",
    },
    "akohub/jobs/ai-marketing-consultant-internship-program": {
        "note": "Shopify 生態的市場與競品研究、店家需求訪談及產品支援，含客戶與合作夥伴溝通。",
    },
    "unme-design/jobs/podcast-intern-4f0": {
        "note": "設計團隊的 Podcast 主題調研、企劃與製作。屬內容工作，適合想試訪談或研究轉譯的人。",
    },
    "sudoresearch/jobs/46536": {
        "period": "學期每週至少 2–3 天 · 工時可談，部分可遠端",
        "note": "量化市場狀態、資料分析和策略驗證。偏交易研究，需能完成研究題與現場報告。",
        "workplace": "hybrid",
        "flexible_work": True,
    },
    "sudoresearch/jobs/26012": {
        "period": "每週 2–3 天 · 工時可談，定期到台北辦公室",
        "note": "追蹤產業與資產、閱讀資料並形成投資觀點。偏區塊鏈與數位資產研究。",
        "flexible_work": True,
    },
    "myproguide-tw/jobs/tour-qc-intern-myproguide": {
        "period": "每週排班 3–5 天、每天 4–6 小時 · 台北實體，可依課表安排",
        "note": "旅遊媒合平台。訪談旅客與導遊、整理回饋資料並提出營運流程改善。最低約每週 12 小時。",
        "flexible_work": True,
    },
    "piccollage/jobs/testing-amp-office-intern-ddd": {
        "period": "2027 年 2 月中至 3 月初到職，可議 · 每週至少 3 天、至少 6 個月 · 須到辦公室",
        "note": "測試 App 並回報產品問題，另支援辦公室營運。是學期開始前後可入職的較長期方案。",
        "winter_status": "other",
    },
}

WATCH_NOTES = {
    "fsc": "掃描金管會公開徵才清單的學生實習公告。",
    "cbc": "掃描央行公開徵才清單。正式行員及研究員職缺依各案資格。",
    "sinica-stat": "2026 年暑期曾開放研究所在學生，4/10 收件截止，實習於 7–8 月辦理。",
    "ntu-bdsrc": "往年有中經院、台經院、露天與企業資料科學專案。2026 年合作案多在 1 月中旬收件。",
    "irisgo": "2026 年暑期做過 Growth Generalist 實習，包含產品測試、使用者回饋與成效追蹤。",
}


def add_listing_notes(post):
    """Clarify work arrangements in currently published campus or institute notices."""
    if post.url == "https://cd.nccu.edu.tw/job/view/4381":
        return replace(
            post, startup=True, flexible_work=True, workplace="hybrid", winter_status="flexible",
            period="3–6 個月可議 · 每月原則至少 64 小時 · 遠端為主，必要時實體",
            note="可選數據分析與資料科學組。可詢問資料清理、建模驗證或 AI 工具評估的專案。",
            eligibility="高中職、大專院校及研究所在學生，科系不限。數據組公告時薪 NT$220–260。",
        )
    if post.id == "sinica-12186":
        return replace(
            post, commitment="part-time", winter_status="flexible", flexible_work=True,
            period="可申請兼任 · 起聘日、總期間及每週時數需洽用人單位",
            note="偏社會學、老化與公衛。公告列英文摘要、EndNote 和文書，未說明研究題目、是否會清理資料或做計量分析。",
            eligibility="大學以上、對量化研究有興趣，社會學、老年學或公衛背景佳。")
    if post.id == "sinica-12264":
        return replace(post, title="醫療、科技與社會小組｜兼任助理", commitment="part-time",
                       winter_status="flexible", period="2027 年 1 月起 · 每週約 2 天 · 結束日未列",
                       note="做學術活動規劃、演講紀要與研究小組協作。接觸醫療社會學，公告未列資料分析或計量任務。")
    if post.id == "sinica-11887":
        return replace(post, note="直接做經濟與計量研究。陳樂昱、蘇俊華團隊徵全職助理，可作為取得學位後的選項。")
    if post.id == "ntu-econ-18559":
        return replace(
            post, flexible_work=True,
            period="起聘彈性，2027/1/1 前為佳 · 初聘 3 個月 · 台大或遠距",
            note="台灣經濟史、都市計畫與區域發展。做歷史資料清理、OCR、資料串聯與 R／GIS。純寒假需與老師談妥縮短期間。",
        )
    return post


def market_links(page, source):
    host = urlsplit(source.url).hostname
    links = {}
    for href, raw_title in re.findall(ANCHOR, page, re.S | re.I):
        url = urlsplit(urljoin(source.url, html.unescape(href)))
        if url.hostname != host or not re.fullmatch(r"/companies/[^/]+/jobs/[^/]+/?", url.path):
            continue
        title = clean_html(raw_title)
        employer = url.path.split("/")[2].lower()
        if title and (RELEVANT.search(title) or employer in STARTUPS):
            links[public_url(url.geturl(), host)] = title
    return links


def structured_posting(url):
    try:
        page = fetch_text(url)
    except HTTPError as error:
        if error.code in {404, 410}:
            error.close()
            return None
        raise
    entries = [json.loads(raw) for raw in re.findall(STRUCTURED, page, re.S | re.I)]
    entry = next((row for row in entries if isinstance(row, dict) and row.get("@type") == "JobPosting"), None)
    if not entry:
        return None
    title = entry["title"].strip()
    description = clean_html(entry.get("description", ""))
    employment = entry.get("employmentType")
    if "INTERN" not in (employment if isinstance(employment, list) else [employment]) and not INTERNSHIP.search(title):
        return None
    # 'Partial Remote Work' or a company location never grants Taiwan-wide remote eligibility.
    places = entry.get("jobLocation") or []
    if isinstance(places, dict):
        places = [places]
    addresses = [place.get("address") or {} for place in places]
    location = " / ".join(dict.fromkeys(
        address.get("streetAddress") or " ".join(filter(None, (
            address.get("addressLocality"), address.get("addressRegion"), address.get("addressCountry")
        ))) for address in addresses
    )).strip(" /")
    workplace = ""
    updated = None
    if url.startswith(CAKE_URL) and (match := re.search(CAKE_PAYLOAD, page, re.S | re.I)):
        details = json.loads(match[1]).get("props", {}).get("pageProps", {}).get("job") or {}
        if details.get("aasm_state", "listed") not in {"listed", "published"}:
            return None
        updated = date_value(details.get("content_updated_at"))
        if details.get("remote") in {"partial_remote_work", "optional_remote_work"}:
            workplace = "hybrid"
    if entry.get("jobLocationType") == "TELECOMMUTE":
        areas = entry.get("applicantLocationRequirements") or []
        if isinstance(areas, dict):
            areas = [areas]
        countries = [area.get("name", "") for area in areas]
        location = "Remote" + (" — " + " / ".join(filter(None, countries)) if countries else "")
        workplace = "remote"
    elif re.search(r"混合式工作|部分遠端|partial remote|hybrid work", description, re.I):
        workplace = "hybrid"
    deadline = date_value(entry.get("validThrough"))
    # Some boards use a sentinel year to represent an unspecified closing date.
    if deadline and deadline.year >= 2099:
        deadline = None
    posted = date_value(entry.get("datePosted"))
    return market_posting(url, title, entry["hiringOrganization"]["name"], location, description,
                          workplace=workplace, posted=posted, deadline=deadline,
                          updated=updated if not (updated and posted and updated < posted) else None)


def market_posting(url, title, company, location, description, **fields):
    path = urlsplit(url).path.split("/companies/", 1)[1]
    employer = path.split("/")[0].lower()
    key = "cake" if url.startswith(CAKE_URL) else "yourator"
    posting = Posting(
        f"{key}-{path}", title, company, url, location, description, commitment="intern",
        startup=employer in STARTUPS, flexible_work=bool(FLEXIBLE_WORK.search(description)), **fields,
    )
    return replace(posting, **MARKET_NOTES.get(path.lower(), {}))


def reviewed_market_postings(today):
    data = json.loads(REVIEWED_POSTINGS.read_text(encoding="utf-8"))
    checked = dt.date.fromisoformat(data["checked"])
    if not 0 <= (today - checked).days < 7:
        return {}
    return {
        url: market_posting(url, role["title"], role["company"], role["location"], role["summary"],
                            workplace=role.get("workplace", ""), posted=date_value(role.get("posted")),
                            updated=date_value(role.get("updated")), checked_manually=checked)
        for url, role in data["postings"].items()
    }


def source_issue(error):
    if isinstance(error, HTTPError):
        error.close()
        return f"HTTP {error.code}"
    return type(error).__name__


def read_market(source, today):
    result = Batch()
    if source.board == "cake":
        pinned = [CAKE_URL + path for path in CAKE_PINNED]
        try:
            page = fetch_text(source.endpoint)
            candidates = market_links(page, source)
            if not candidates:
                raise ValueError("No job links in the public listing")
        except SOURCE_ERRORS as error:
            result.issues.append(f"刊登清單：{source_issue(error)}")
            candidates = {}
        urls = list(dict.fromkeys(pinned + list(candidates)))[:26]
    else:
        urls = [YOURATOR_URL + path for path in SUDO_PINNED]
    reviewed = reviewed_market_postings(today)
    with ThreadPoolExecutor(max_workers=5) as workers:
        for url, pending in zip(urls, [workers.submit(structured_posting, url) for url in urls]):
            try:
                post = pending.result()
                result.examined += 1
                if post:
                    result.postings.append(post)
            except SOURCE_ERRORS as error:
                result.issues.append(f"{urlsplit(url).path.rsplit('/', 1)[-1]}：{source_issue(error)}")
                if url in reviewed:
                    result.postings.append(reviewed[url])
    return result


WATCH_SCOPES = {
    "fsc": (r'<div class="newslist"[^>]*>', r"dtable=JobHunts", "www.fsc.gov.tw"),
    "cbc": (r'<section class="lp apply">', r"/tw/sp-onre-content-", "www.cbc.gov.tw"),
    "sinica-stat": (r"暑期實習生研究計畫", r"/20\d{2}internship", "www3.stat.sinica.edu.tw"),
    "ntu-bdsrc": (r'<div class="view-content row">', r"/zh_tw/node/\d+$", "bdsrc.ntu.edu.tw"),
    "irisgo": (r"Open roles", r"/careers/|/jobs/|/positions/|/apply/|jobs\.", None),
}


def read_watch(source, today):
    page = fetch_text(source.endpoint)
    marker, path_pattern, host = WATCH_SCOPES[source.board]
    section = re.search(marker, page, re.I)
    if not section:
        raise ValueError("Public announcement list format changed")
    result = Batch(examined=1)
    found = {}
    for href, raw_title in re.findall(ANCHOR, page[section.start():], re.S | re.I):
        url = urljoin(source.url, html.unescape(href))
        if not re.search(path_pattern, url, re.I) or not url.startswith("https://"):
            continue
        title = clean_html(raw_title).replace("\n", " ")
        if source.board == "sinica-stat":
            year = re.search(r"/(20\d{2})internship", url)
            if not year or int(year[1]) < today.year + (today.month >= 9):
                continue
            title = f"{year[1]} 暑期實習生研究計畫"
        if source.board == "ntu-bdsrc":
            academic_year = re.search(r"\b(1\d{2})\s*學年", title)
            if academic_year and int(academic_year[1]) < today.year - 1911 - (today.month < 8):
                continue
        if INTERNSHIP.search(title):
            found[public_url(url, host, keep_query=True)] = title
    result.announcements = [{"url": url, "title": title} for url, title in list(found.items())[:8]]
    return result
