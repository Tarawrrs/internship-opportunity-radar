"""Recheck individually reviewed notices on department and employer pages."""

from dataclasses import replace
from datetime import date
from urllib.error import HTTPError

from job_sources import Batch, Posting, SOURCE_ERRORS, clean_html, fetch_text


VERIFIED_ON = date(2026, 12, 4)
POSTINGS = {
    "sinica-econ": (
        (
            Posting(
                "sinica-predoc-8262", "楊子霆研究團隊｜兼任研究助理", "中研院經濟所",
                "https://www.econ.sinica.edu.tw/predoc/posts/8262", "台北市南港區中研院經濟所或資料中心",
                "公共、健康與勞動經濟。行政資料清理、因果推論、實證分析與學術行政。",
                commitment="part-time", rolling_open=True, winter_status="flexible",
                period="公告原訂 2026 年 8 月起聘 · 計畫以 1–2 年為期 · 工時與新一梯時間待確認",
                note="用政府行政資料研究租稅、勞動與健保。實證內容與經濟訓練直接相關。",
                eligibility="不限科系，熟悉或願意學習 Stata／R，需附研究作品或課堂報告。",
                verification_note="正式公告仍可讀取，原訂起聘已過，尚未確認仍有名額。",
            ),
            ("楊子霆", "資料處理與實證分析", "2026年8月起聘"),
        ),
    ),
    "campus-research": (
        (
            Posting(
                "ntpu-fin-184", "營運資料分析與流程自動化實習生", "群益金鼎證券",
                "https://finc.ntpu.edu.tw/data/15/184", "台北市松山區",
                "協助內部營運資料整理與分析，以及例行流程自動化。Python、Selenium、MSSQL、VBA。",
                commitment="intern", posted=date(2026, 12, 1),
                period="公告未列起迄日、週工時或收件截止日",
                note="北大財政系 12/1 轉知的業管職缺，做營運資料及自動化。",
            ),
            ("群益證實習招募資訊", "例行作業流程自動化", "歡迎有興趣的同學踴躍投遞履歷"),
        ),
        (
            Posting(
                "ntutec-internships", "新創培育與專案實習", "台大創創中心",
                "https://tec.ntu.edu.tw/careers#internship-program", "台北市中正區台大水源校區",
                "新創培育、企業合作與投資社群的專案協作。",
                commitment="intern", rolling_open=True, winter_status="flexible",
                period="全年收件 · 依當期專案安排，時數、起迄與支薪條件個別確認",
                note="可在投遞時說明想試的題目及可投入的時段。有意支援活動現場也可詢問計時工讀。",
            ),
            ("全年開放投遞", "實習生與工讀生培育計畫"),
        ),
        (
            Posting(
                "nccu-econ-41562", "黃柏鈞老師｜勞動經濟兼任研究助理", "政大經濟系",
                "https://econo.nccu.edu.tw/PageDoc/Detail?fid=6299&id=41562", "台北市文山區政大經濟系",
                "用雇主與受雇者配對資料分析最低工資、外送勞動、AI 與薪資不均，協助資料整理與計量分析。",
                commitment="part-time", posted=date(2026, 6, 17), winter_status="flexible",
                period="兼任時數可議 · 起迄日與實際工作地點待確認",
                note="與勞動經濟和應用個體計量直接相關，也有研究行政。",
                verification_note="系所仍列 2026/6/17 公告，未列截止日，尚未確認目前名額。",
            ),
            ("黃柏鈞老師誠徵研究助理", "資料整理與計量分析"),
        ),
        (
            Posting(
                "ntu-social-work-50730414", "蔡貞慧老師｜社福方案成效兼任研究助理", "台大社會工作學系",
                "https://ntusw.ntu.edu.tw/zh_tw/news/-%E5%BE%B5%E6%89%8D-%E5%9C%8B%E7%AB%8B%E8%87%BA%E7%81%A3%E5%A4%A7%E5%AD%B8%E7%A4%BE%E6%9C%83%E5%B7%A5%E4%BD%9C%E5%AD%B8%E7%B3%BB%E8%94%A1%E8%B2%9E%E6%85%A7%E5%89%AF%E6%95%99%E6%8E%88-%E8%AA%A0%E5%BE%B5%E5%B0%88%E4%BB%BB%E5%8F%8A%E5%85%BC%E4%BB%BB%E7%A0%94%E7%A9%B6%E5%8A%A9%E7%90%86-50730414",
                "台北市大安區台大社工系（部分資料蒐集需出差）",
                "研究社會福利方案成效，協助統計資料分析或質性資料分析。",
                commitment="part-time", posted=date(2026, 4, 17), rolling_open=True,
                winter_status="flexible", period="每週至少 8 小時 · 期間待確認", flexible_work=True,
                eligibility="大學部或研究所在學生，有研究法與統計基礎。",
                note="可詢問是否能負責量化分析，以及資料能支持何種成效評估。",
                verification_note="公告為 2026 年 4 月刊登，採隨到隨審，尚未確認目前名額。",
            ),
            ("社會福利方案之成效分析研究", "每週至少可投入 8小時以上"),
        ),
    ),
    "shopline": (
        (
            Posting(
                "shopline-Ujgi4rGMS1", "AI Skill 開發實習生 (Agent Skill Builder Intern)", "SHOPLINE 商線科技",
                "https://shopline.applytojob.com/apply/Ujgi4rGMS1/AI-Skill-Agent-Skill-Builder-Intern",
                "台北市中山區", "分析工作流程、編寫 Agent Skill、測試工具行為與評估輸出品質。",
                commitment="intern", posted=date(2026, 11, 11), startup=True,
                note="訪談需求、定義工具流程、設計測試案例並依回饋修訂。公告列試算表交叉分析能力。",
                period="台北上班 · 公告未列最低工時、起迄日或收件截止日",
            ),
            ("Agent Skill Builder Intern", "上班地點：台北市中山區", "驗證 MCP 工具"),
        ),
        (
            Posting(
                "shopline-V2GCEymjVq", "產品 FAQ 內容實習生", "SHOPLINE 商線科技",
                "https://shopline.applytojob.com/apply/V2GCEymjVq/Product-Copywriter-Intern", "台北市",
                "電商產品功能測試、營運教學內容及商家常見問題。",
                commitment="intern", startup=True,
                note="與產品管理和客戶成功團隊合作，以產品文件與操作教學為主。",
                period="每週至少 3 天 · 至少 6 個月 · 未列截止日",
            ),
            ("Product Copywriter Intern", "至少三個工作天", "Taipei, Taiwan"),
        ),
    ),
}


def read_selected_postings(source, today):
    result = Batch()
    for posting, expected in POSTINGS[source.board]:
        try:
            page = fetch_text(posting.url)
        except SOURCE_ERRORS as error:
            if isinstance(error, HTTPError):
                error.close()
                if error.code in {404, 410}:
                    result.examined += 1
                    continue
            result.issues.append(f"{posting.title}：{type(error).__name__}")
            if 0 <= (today - VERIFIED_ON).days < 7:
                result.postings.append(replace(posting, checked_manually=VERIFIED_ON))
            continue
        result.examined += 1
        if source.board == "shopline" and 'id="form_submit_new_resume"' not in page:
            continue
        text = " ".join(clean_html(page).split())
        if all(marker in text for marker in expected):
            result.postings.append(posting)
        else:
            result.issues.append(f"{posting.title}：公告內容有變")
    return result
