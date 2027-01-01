"""HTML pages. Pages are shells; data comes from the API."""
from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from app.config import BASE_DIR, get_settings
from app.services.icons import icon
from app.services.kb import CATEGORIES, HELPLINES, PORTALS, REVIEWED_ON

router = APIRouter(include_in_schema=False)
templates = Jinja2Templates(BASE_DIR / "templates")
templates.env.globals.update(icon=icon, settings=get_settings(), categories=CATEGORIES, helplines=HELPLINES, portals=PORTALS, reviewed_on=REVIEWED_ON)
templates.env.trim_blocks = templates.env.lstrip_blocks = True

PAGES = {  # path: (template, title, description)
    "/": ("home", "JurisPath: know what to do next", "Tell us your legal problem in plain words. Get your rights, the right place to go, and the documents to act, for India."),
    "/start": ("start", "Start a case", "Describe what happened in your own words."),
    "/cases": ("cases", "My cases", "Your cases, next steps and dates."),
    "/tools": ("tools", "All tools", "Every JurisPath tool in one place."),
    "/legallens": ("lens", "LegalLens: read a contract", "Find risky clauses and missing protections before you sign."),
    "/scamshield": ("scam", "ScamShield: check a message", "Check a message, link or screenshot for scam signs."),
    "/roi": ("roi", "Is it worth it? Legal ROI Calculator", "Compare the cost, time and likely recovery of each legal route."),
    "/court": ("court", "Court Simulator", "Practise answering a judge and the other side's lawyer."),
    "/saath": ("saath", "Saath: you may not be the only one", "Find others with a problem with the same person or company, privately, and act together."),
    "/portals": ("portals", "Government portals", "Official portals and helplines, with what each one is for."),
    "/memory": ("memory", "Law Memory", "Keep agreements and warranties, and never miss a date."),
    "/provenance": ("provenance", "Provenance Pack", "Prove that a photo or file has not been changed."),
    "/advocates": ("advocates", "Find an advocate", "Verified advocates and free legal aid."),
    "/advocate/desk": ("desk", "Advocate desk", "Register, and answer requests."),
    "/sos": ("sos", "SOS", "Emergency help and alerts."),
    "/account": ("account", "My account", "Your details, data and privacy."),
    "/login": ("login", "Sign in", "Sign in or create an account."),
    "/admin": ("admin", "Admin", "Verify advocates."),
    "/shared": ("case", "Shared case", "A case shared with you."),
    "/help": ("help", "Help", "How JurisPath works."),
    "/privacy": ("privacy", "Privacy", "What we keep, why, and how to delete it."),
    "/terms": ("terms", "Terms of use", "The rules for using JurisPath."),
}
OLD = {"index.html": "/", "describe-problem.html": "/start", "dashboard.html": "/cases", "legal-dna.html": "/cases", "know-your-rights.html": "/cases", "justice-router.html": "/cases", "evidence-vault.html": "/cases",
       "features.html": "/tools", "gov-portals.html": "/portals", "legallens.html": "/legallens", "scamshield.html": "/scamshield", "roi-calculator.html": "/roi", "court-simulator.html": "/court", "court-session.html": "/court",
       "advocate.html": "/advocates", "sos.html": "/sos", "survivor-vault.html": "/daily"}


def render(request: Request, template: str, title: str, about: str, status: int = 200, **extra) -> Response:
    return templates.TemplateResponse(request, f"{template}.html", {"title": title, "about": about, "page": template, **extra}, status_code=status, headers={"Cache-Control": "no-cache"})


def _page(path: str):
    def view(request: Request):
        if path == "/saath" and not get_settings().saath_enabled:
            return RedirectResponse("/tools")
        return render(request, *PAGES[path])
    return view


for _path in PAGES:
    router.add_api_route(_path, _page(_path), methods=["GET", "HEAD"])
for _old, _new in OLD.items():
    router.add_api_route(f"/{_old}", (lambda target: lambda: RedirectResponse(target, 301))(_new), methods=["GET"])


@router.get("/case/{case_id}")
def case_page(case_id: str, request: Request):
    return render(request, "case", "Your case", "Rights, route, evidence and dates for your case.")


@router.get("/daily")
def daily(request: Request):
    """Looks like an everyday page on purpose. No branding, no SOS button, nothing cached."""
    return templates.TemplateResponse(request, "daily.html", {}, headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow"})


@router.get("/manifest.webmanifest")
def manifest():
    return FileResponse(BASE_DIR / "static" / "manifest.webmanifest", media_type="application/manifest+json")


@router.get("/robots.txt")
def robots():
    return Response("User-agent: *\nDisallow: /api/\nDisallow: /case/\nDisallow: /cases\nDisallow: /shared\nDisallow: /account\nDisallow: /admin\n", media_type="text/plain")
