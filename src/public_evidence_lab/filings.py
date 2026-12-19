"""Selected numeric facts transcribed from three FY2024 consolidated statements.

Source units are USD millions. The included years are fiscal years, not aligned quarters.
"""
from .schemas import Document

# Each row is (period end, revenue/net sales, research & development, net income).
STATEMENTS = {
    "Apple": (
        "https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm",
        [
            ("2022-09-24", 394328, 26251, 99803),
            ("2023-09-30", 383285, 29915, 96995),
            ("2024-09-28", 391035, 31370, 93736),
        ],
    ),
    "Microsoft": (
        "https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm",
        [
            ("2022-06-30", 198270, 24512, 72738),
            ("2023-06-30", 211915, 27195, 72361),
            ("2024-06-30", 245122, 29510, 88136),
        ],
    ),
    "Alphabet": (
        "https://www.sec.gov/Archives/edgar/data/1652044/000165204425000014/goog-20241231.htm",
        [
            ("2022-12-31", 282836, 39500, 59972),
            ("2023-12-31", 307394, 45427, 73795),
            ("2024-12-31", 350018, 49326, 100118),
        ],
    ),
}


def filing_documents() -> list[Document]:
    result = []
    for company, (url, years) in STATEMENTS.items():
        for end, revenue, research, income in years:
            title = f"{company} fiscal year {end[:4]}"
            revenue_label = "Net sales" if company == "Apple" else "Revenue"
            result.append(
                Document(
                    id=f"filing-{company.lower()}-{end[:4]}",
                    source_url=url,
                    synthetic=False,
                    title=title,
                    text=(
                        f"{title} ended {end}. Amounts in USD millions. "
                        f"{revenue_label}: {revenue:,}. "
                        f"Research and development: {research:,}. Net income: {income:,}. "
                        "Source: Form 10-K, consolidated results.\n"
                    ),
                )
            )
    return result

