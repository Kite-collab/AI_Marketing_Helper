"""Unit tests for review-chrome stripping, complaint-portal noise filtering, and branch-location checks."""
from __future__ import annotations

from app.schemas.business import BusinessDNA
from app.services.evidence.customer_intelligence import CustomerIntelligenceService
from app.services.evidence.extractor import EvidenceExtractor, clean_review_chrome, is_review_noise
from app.services.research.page_fetcher import PageFetcher
from app.services.research.source_ranker import SourceRanker


def test_clean_review_chrome_strips_mouthshut_and_complaint_ui():
    assert clean_review_chrome("Helpful Found this helpful?") == ""
    assert is_review_noise("Helpful Found this helpful?")

    byline = (
        "Helpful 2 other people found this review helpful 2 found this helpful "
        "Write a comment Report Copy J Joy123* from Delhi,"
    )
    cleaned_byline = clean_review_chrome(byline)
    assert is_review_noise(cleaned_byline)

    complaint1 = (
        "File a Complaint Wow Momo Foods Pvt Ltd 1 Submit a Complaint 69 COMPLAINTS "
        "Food Wow Momo Foods Pvt Ltd Rank #41-60 Wow M"
    )
    assert is_review_noise(complaint1)

    complaint2 = (
        "Write a comment Report Copy S shivamb822 from New delhi, Delhi Aug 25, 2023 "
        "Report Copy Regarding very bad quality food"
    )
    assert clean_review_chrome(complaint2) == "Regarding very bad quality food"

    complaint3 = (
        "Write a comment Report Copy N [email protected] Jun 4, 2023 "
        "Report Copy Hair found in momo and rude behaviour of staff A"
    )
    assert clean_review_chrome(complaint3) == "Hair found in momo and rude behaviour of staff"

    complaint4 = (
        "Write a comment Report Copy S [email protected] Apr 15, 2023 "
        "Report Copy Worst quality food Address: 1, Ayyappan Koil St"
    )
    assert clean_review_chrome(complaint4) == "Worst quality food"

    assert is_review_noise("I have also registered this complaint with Zomato...")


def test_extractor_preserves_real_reviews_and_rejects_ui_chrome():
    raw_snippet = (
        "Helpful Found this helpful?\n"
        "Helpful 2 other people found this review helpful 2 found this helpful "
        "Write a comment Report Copy J Joy123* from Delhi,\n"
        "Write a comment Report Copy N [email protected] Jun 4, 2023 "
        "Report Copy Hair found in momo and rude behaviour of staff A\n"
        "Write a comment Report Copy S [email protected] Apr 15, 2023 "
        "Report Copy Worst quality food Address: 1, Ayyappan Koil St\n"
        "Helpful staff and fresh steamed momos at Kothrud."
    )
    extractor = EvidenceExtractor()
    claims = extractor.extract_from_text(
        raw_snippet, source_category="review_platform", is_fetched_page=False
    )
    texts = [c.claim for c in claims]

    assert "Hair found in momo and rude behaviour of staff" in texts
    assert "Worst quality food" in texts
    assert any("Helpful staff and fresh steamed momos" in t for t in texts)
    assert not any("found this helpful" in t.lower() for t in texts)
    assert not any("report copy" in t.lower() for t in texts)
    assert not any("[email protected]" in t.lower() for t in texts)
    assert not any("joy123" in t.lower() for t in texts)


def test_page_fetcher_strips_buttons_cf_email_and_separates_cards():
    html = """
    <html><body>
      <div>
        <button>Helpful</button><span>Found this helpful?</span>
        <a class="__cf_email__" data-cfemail="abc">[email protected]</a>
        <p>Write a comment Report Copy Hair found in momo and rude behaviour of staff</p>
      </div>
      <div><p>Worst ever experience with cold momos.</p></div>
    </body></html>
    """
    extracted = PageFetcher()._extract_text(html)
    assert "Found this helpful?" in extracted  # preserved inside span, separated by line
    assert "[email protected]" not in extracted
    assert "Helpful" not in extracted
    assert "\n" in extracted


def test_customer_intelligence_prioritizes_location_and_drops_noise():
    dna = BusinessDNA(
        name="Wow Momos",
        industry="Cafe / Coffee Shop",
        location="Kothrud, Pune",
        target_customer="Students and young professionals",
        products_services="Steamed momos, pan fried momos",
        primary_goal="Increase local footfall",
    )
    evidence = [
        {
            "id": "e1",
            "claim": "Helpful Found this helpful?",
            "evidence_category": "customer_preference",
            "source_category": "review_platform",
            "validation_status": "valid",
            "is_duplicate": False,
        },
        {
            "id": "e2",
            "claim": "Great variety of momos and dips.",
            "evidence_category": "customer_preference",
            "source_category": "review_platform",
            "source_url": "https://mouthshut.com/wow-momo-reviews",
            "validation_status": "valid",
            "is_duplicate": False,
        },
        {
            "id": "e3",
            "claim": "Steamed momos in Kothrud, Pune were fresh and served fast.",
            "evidence_category": "customer_preference",
            "source_category": "review_platform",
            "source_url": "https://zomato.com/pune/wow-momo-kothrud/reviews",
            "validation_status": "valid",
            "is_duplicate": False,
        },
        {
            "id": "e4",
            "claim": "Write a comment Report Copy N [email protected] Jun 4, 2023 Report Copy Hair found in momo and rude behaviour of staff A",
            "evidence_category": "customer_complaint",
            "source_category": "review_platform",
            "validation_status": "uncertain",
            "is_duplicate": False,
        },
    ]
    ci = CustomerIntelligenceService().analyze("run_wow", evidence, dna=dna)
    # Local Kothrud/Pune review ranks ahead of generic national reviews; UI chrome is dropped
    assert ci.what_customers_like == [
        "Steamed momos in Kothrud, Pune were fresh and served fast.",
        "Great variety of momos and dips.",
    ]
    assert ci.what_customers_dislike == ["Hair found in momo and rude behaviour of staff"]


def test_source_ranker_matches_brand_with_punctuation_and_local_city():
    dna = BusinessDNA(
        name="Wow Momos",
        industry="Cafe / Coffee Shop",
        location="Kothrud",
        target_customer="Students",
        products_services="Momos",
        primary_goal="Local growth",
    )
    sources = [
        {
            "source_id": "national",
            "url": "https://mouthshut.com/wow-momos-reviews",
            "domain": "mouthshut.com",
            "title": "Wow Momos Reviews",
            "source_category": "review_platform",
            "query_category": "customer_reviews",
            "snippet": "Wow Momos reviews across India for steamed momos and snacks.",
        },
        {
            "source_id": "local",
            "url": "https://zomato.com/pune/wow-momo-kothrud/reviews",
            "domain": "zomato.com",
            "title": "Wow! Momo, Kothrud Reviews",
            "source_category": "review_platform",
            "query_category": "customer_reviews",
            "snippet": "Wow! Momo in Kothrud serves fresh momos with quick cafe service.",
        },
    ]
    ranked = SourceRanker().rank_and_select(sources, dna, max_sources=2)
    assert ranked[0].source_id == "local"


def test_late_hours_not_complaint_read_more_stripped_and_no_midword_chop():
    extractor = EvidenceExtractor()

    # Opening hours mentioning "late morning to late evening" must not become a complaint
    hours_claims = extractor.extract_from_text(
        "Momos in Kamla Nagar are usually available from around late morning to late evening at most places.",
        source_category="review_platform",
        is_fetched_page=False,
    )
    assert not any(c.evidence_category == "customer_complaint" for c in hours_claims)

    # Real lateness still registers as a complaint
    late_claims = extractor.extract_from_text(
        "Delivery was very late and the momos arrived cold.",
        source_category="review_platform",
        is_fetched_page=False,
    )
    assert any(c.evidence_category == "customer_complaint" for c in late_claims)

    # "Read more [...]" prefix is cleanly removed
    assert clean_review_chrome("Read more [...] Wow momo is an amazing franchise.") == "Wow momo is an amazing franchise."

    # Long claims over 120 chars are not cut off mid-word (e.g. "cheese chi")
    long_claim = (
        "They truly did something wonderful with this Tibetan delight called Momo, "
        "their renditions of momo range from cheese chilli momos to tandoori platters."
    )
    dna = BusinessDNA(
        name="Wow Momos",
        industry="Cafe / Coffee Shop",
        location="Kothrud",
        target_customer="Students",
        products_services="Momos",
        primary_goal="Local growth",
    )
    ci = CustomerIntelligenceService().analyze(
        "run_long",
        [
            {
                "id": "e1",
                "claim": long_claim,
                "evidence_category": "customer_preference",
                "source_category": "review_platform",
                "validation_status": "valid",
                "is_duplicate": False,
            },
        ],
        dna=dna,
    )
    assert ci.what_customers_like == [long_claim]

