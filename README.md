# Semestrálny projekt – Programovanie v Pythone

**Študent:** Kyrylo Sushyi (`ks615yf`)  
**Názov projektu:** GameDealPulse – Sledovač zliav a cenovej histórie videohier  
**Predmet:** Programovanie v Pythone 2026/2027 (KPI FEI TUKE)  
**Zadanie predmetu:** https://marek-horvath.github.io/python/projekt/

---

## O projekte

### Krátky popis

**GameDealPulse** je webová aplikácia a analytický nástroj v jazyku Python na vyhľadávanie, porovnávanie a dlhodobé sledovanie cien videohier naprieč viac ako 30 digitálnymi obchodmi (Steam, GOG, Epic Games Store, Humble Bundle, Fanatical a pod.). Projekt rieši problém roztrieštenosti zliav medzi rôznymi platformami tým, že agreguje aktuálne ponuky, ukladá lokálnu cenovú históriu v SQLite a automaticky upozorňuje používateľa e-mailom, ak cena hry klesne pod jeho cieľovú hranicu.

### Aktuálna funkcionalita

- **Vyhľadávanie a agregácia zliav v reálnom čase:** Asynchrónny klient pre CheapShark API s normalizáciou obálok cez Steam CDN.
- **Lokálna databáza, kešovanie a história cien:** Ukladanie používateľov, zoznamu želaní (`Wishlist`), lokálnej keše API odpovedí (`GameCache`) a časových snímok cien (`PriceHistory`) v SQLite, vďaka čomu aplikácia funguje spoľahlivo aj pri výpadku siete alebo rate-limite.
- **Analytika trhu a trendov:** Výpočet minimálnej, mediánovej a priemernej ceny, cenového rozptylu, najvýhodnejšieho obchodu a trendu vývoja ceny (`dropping` / `rising` / `stable`) pomocou `pandas`.
- **Bezpečná autentifikácia:** Registrácia a prihlásenie používateľov s `bcrypt` hashovaním hesiel a bezstavovými JWT tokenmi (`PyJWT`).
- **Automatizované notifikácie na pozadí:** Periodický plánovač (`APScheduler`) sleduje aktívne položky vo wishliste a odosiela HTML upozornenia cez Resend API (alebo do konzoly v bezpečnom **Mock režime**, ak nie je nastavený API kľúč).
- **Webové používateľské rozhranie (SPA):** Predkompilovaný React + Vite frontend (`frontend/dist/`) priamo obsluhovaný serverom FastAPI bez potreby inštalovať Node.js pri spustení.

### Plánovaná funkcionalita (ďalší rozvoj)

- Grafická vizualizácia dlhodobej cenovej krivky v detaile hry (interaktívny graf z `/deals/{game_id}/history`).
- Export sledovaných hier a analytických prehľadov do CSV/JSON pre osobné štatistiky používateľa.
- Príprava finálnej technickej dokumentácie v PDF (10–15 strán) a 5-minútovej videoprezentácie.

### Použité technologické oblasti

1. **Webový backend a REST API (`FastAPI`, `Uvicorn`, `Pydantic`):** Hlavná aplikačná vrstva poskytujúca REST endpointy pre autentifikáciu (`/auth`), vyhľadávanie a históriu zliav (`/deals`), správu wishlistu (`/wishlist`) a automatickú OpenAPI dokumentáciu (`/docs`), ako aj servírovanie statickej webovej aplikácie.
2. **Databáza a ORM (`SQLAlchemy`, `SQLite`):** Relačné modely `User`, `Game`, `Wishlist`, `PriceHistory` a `GameCache` zabezpečujúce perzistenciu používateľských dát, lokálnu cenovú históriu a odolnosť voči výpadkom externého API.
3. **HTTP a externé API (`httpx`):** Asynchrónna komunikácia s verejným API CheapShark a e-mailovou službou Resend s ošetrením timeoutov a fallbackom do lokálnej keše.
4. **Automatizácia a plánovanie úloh na pozadí (`APScheduler`):** Periodická úloha (`check_prices_job`), ktorá pravidelne kontroluje ceny sledovaných hier, ukladá nové cenové snímky do `PriceHistory` a spúšťa e-mailové notifikácie.
5. **Spracovanie a analýza dát (`pandas`):** Výpočet štatistických metrík naprieč obchodmi (medián, priemer, smerodajná odchýlka cien, maximálna zľava) a časová analýza cenového trendu nad záznamami z `PriceHistory` a súhrn wishlistu (`/wishlist/analytics`).

---

## Inštalácia a spustenie

> [!NOTE]
> Skompilovaný frontend (`frontend/dist/`) je už súčasťou repozitára. Na spustenie celej aplikácie vrátane webového rozhrania **stačí iba Python 3.10+** (Node.js nie je potrebný).

### 1. Klonovanie repozitára

```bash
git clone git@git.kpi.fei.tuke.sk:python/2026/kyrylo-sushyi.git
cd kyrylo-sushyi
```

### 2. Vytvorenie virtuálneho prostredia a inštalácia závislostí

#### Windows (PowerShell):
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

#### Linux / macOS:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. Spustenie aplikácie (jedným príkazom)

Skript `run.py` automaticky vytvorí predvolený `.env` z `.env.example` (ak ešte neexistuje), inicializuje SQLite databázu v `data/app.db` a spustí server:

```bash
python run.py
```

Alebo priamo cez `uvicorn`:

```bash
python -m uvicorn src.main:app --port 8000
```

Po spustení otvorte v prehliadači:
- **Webová aplikácia:** [http://127.0.0.1:8000](http://127.0.0.1:8000)
- **Swagger / OpenAPI dokumentácia:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

---

## Základné použitie a testovanie

1. Na hlavnej stránke sa zobrazia najvýhodnejšie aktuálne zľavy a vyhľadávací panel (zadajte aspoň 3 znaky, napr. `Witcher` alebo `Cyberpunk`).
2. Kliknutím na kartu hry sa otvorí detail s porovnaním cien naprieč obchodmi, štatistikami trhu a lokálne zaznamenanou históriou cien.
3. Po registrácii/prihlásení je možné hru pridať do wishlistu s cieľovou cenou a otestovať odoslanie upozornenia (v konzole servera v Mock režime, alebo cez Resend pri nastavení `RESEND_API_KEY` v `.env`).

### Spustenie automatizovaných testov

Testy sú plne izolované (používajú in-memory SQLite databázu a mockované externé HTTP volania, takže bežia rýchlo aj offline):

```bash
pytest -v
```

---

## Konfigurácia (`.env`) a bezpečnosť

Voliteľné premenné prostredia sú zdokumentované v [`.env.example`](.env.example):

```env
APP_NAME=GameDealPulse
APP_ENV=development
APP_PORT=8000
SECRET_KEY=change_this_to_a_secure_random_key_for_jwt_session
DATABASE_URL=sqlite:///./data/app.db
CHEAPSHARK_BASE_URL=https://www.cheapshark.com/api/1.0
RESEND_API_KEY=your_resend_api_key_here
SENDER_EMAIL=onboarding@resend.dev
```

- **Tajné údaje:** Súbor `.env` a lokálne databázy `*.db` sú vylúčené v `.gitignore`.
- **Heslá a tokeny:** Heslá sú hashované pomocou `bcrypt`; autentifikácia využíva podpísané JWT tokeny.

---

## Štruktúra projektu

```text
kyrylo-sushyi/
├── src/
│   ├── database/             # SQLAlchemy modely (User, Game, Wishlist, PriceHistory, GameCache)
│   ├── routes/               # FastAPI routery (/auth, /deals, /wishlist)
│   ├── schemas/              # Pydantic validačné schémy
│   ├── services/             # CheapShark klient, price_tracker (keš a história), analytics (pandas), mailer, scheduler
│   ├── utils/                # Bcrypt a JWT bezpečnostné helpery
│   ├── config.py             # Konfigurácia cez Pydantic Settings
│   └── main.py               # Vstupný bod FastAPI a pripojenie SPA
├── frontend/                 # React 19 + Vite zdrojový kód a predkompilovaný výstup v dist/
├── tests/                    # Jednotkové a integračné pytest testy (offline)
├── run.py                    # Jednopríkazový spúšťač aplikácie
├── Dockerfile                # Multi-stage Docker build (Node + Python)
├── .env.example              # Šablóna premenných prostredia
├── requirements.txt          # Python závislosti
└── README.md                 # Dokumentácia projektu
```

---

## Zdroje a použité nástroje

- **Externé API a dokumentácia:** [CheapShark API Docs](https://apidocs.cheapshark.com/), [Resend API Docs](https://resend.com/docs)
- **Frameworky a knižnice:** FastAPI, SQLAlchemy, Pydantic, HTTPX, Pandas, APScheduler, PyJWT, Bcrypt, React, Vite, Tailwind CSS
- **AI nástroje:** Pri návrhu štruktúry testov, refaktoringu analytiky a vylepšeniach dokumentácie boli ako pomocný nástroj využité AI asistenti (Antigravity / LLM), pričom všetok kód bol overený a otestovaný.
