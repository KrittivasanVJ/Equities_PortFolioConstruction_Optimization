/**
 * Every function the Architecture page shows: where it is in the repository, and what it does
 * in plain words (the "Explanation" side of the code window).
 *
 * The code itself is not typed in here. `sources.test.ts` copies each block out of its real
 * file into `sources.generated.json`, and fails as soon as a file no longer matches, so the
 * page always shows the code that runs. After changing a function shown here, refresh the copy
 * with `npx vitest run -u src/content/architecture` (in frontend/).
 */
import type { BlockSpec } from "./extract";

export interface Explanation {
  /** One sentence: what the block is for. */
  summary: string;
  /** What it does, in order. */
  steps: string[];
}

interface BlockEntry {
  spec: BlockSpec;
  explain: Explanation;
}

const FRONTEND = "frontend/src";
const API = "backend/portfolio_api";
const ENGINE = "src/portfolio_lib";

export const BLOCKS = {
  // ------------------------------------------------------------------ the browser
  "page.periodBuild": {
    spec: {
      name: "PeriodStep · build",
      file: `${FRONTEND}/steps/PeriodStep.tsx`,
      start: "const build = async () => {",
    },
    explain: {
      summary: "What the “Build the portfolios” button in step 2 runs.",
      steps: [
        "Calls run() from the analysis state and waits for it.",
        "run() answers true when the analysis has arrived, false when it failed.",
        "On success it opens step 3. On failure step 2 stays open and shows the reason.",
      ],
    },
  },
  "page.signInSubmit": {
    spec: {
      name: "SignInPage · submit",
      file: `${FRONTEND}/pages/SignInPage.tsx`,
      start: "const submit = async (event: FormEvent) => {",
    },
    explain: {
      summary: "Runs when the sign-in form is sent.",
      steps: [
        "Stops the browser’s own form submission and shows the button as busy.",
        "Calls signIn(email, password) from the sign-in state. The field accepts a username or an email address.",
        "On success it opens the page the user asked for (step 1 by default). On failure it shows the server’s message, such as “Username or password is incorrect.”",
      ],
    },
  },
  "page.reviewEffect": {
    spec: {
      name: "ReviewPage · open the link",
      file: `${FRONTEND}/pages/ReviewPage.tsx`,
      start: "useEffect(() => {",
    },
    explain: {
      summary: "Runs when someone opens a reviewer link, /review#<token>.",
      steps: [
        "Runs only once, because React may run effects twice in development.",
        "Takes the token from the part after #, which a browser never sends to a server when it loads the page, and removes it from the address bar.",
        "A link without a token shows an error.",
        "Otherwise it calls openReviewLink(token). On success it opens step 1; on failure it shows the reason, for example an expired link.",
      ],
    },
  },
  "page.useSource": {
    spec: {
      name: "useSource",
      file: `${FRONTEND}/code/CodeWindow.tsx`,
      start: "function useSource(topic: CodeTopic)",
    },
    explain: {
      summary: "Loads the code a “Show the code” window shows, once per window.",
      steps: [
        "Calls api.source(topic) when the window opens.",
        "Keeps the code, or the error message, for the left half of the window.",
        "Ignores an answer that arrives after the window has been closed.",
      ],
    },
  },
  "state.run": {
    spec: {
      name: "AnalysisProvider · run",
      file: `${FRONTEND}/analysis/AnalysisContext.tsx`,
      start: "const run = useCallback(async () => {",
    },
    explain: {
      summary:
        "Asks the server for the analysis of the current inputs, and keeps the answer for steps 3–6.",
      steps: [
        "Marks the analysis as running (the button shows “Working…”) and clears the last error.",
        "Sends the current inputs, the tickers, the dates and the factor model, with api.analyse.",
        "Stores the answer together with the inputs it was built from, so a later change of the inputs can be flagged as out of date.",
        "Keeps the chosen λ and factor when they still exist; otherwise it starts from the server’s default λ.",
        "On an error it keeps the server’s message, which step 2 shows.",
      ],
    },
  },
  "state.loadMeta": {
    spec: {
      name: "AnalysisProvider · load the settings",
      file: `${FRONTEND}/analysis/AnalysisContext.tsx`,
      start: "useEffect(() => {",
    },
    explain: {
      summary:
        "Runs once, when the app opens: fetches the defaults, the factor model and the limits.",
      steps: [
        "Calls api.meta() once, when the app first renders.",
        "Keeps the answer. Steps 1 and 2 take their defaults and limits from it, so none are written into the browser code.",
        "Without remembered inputs, it starts from the server’s default stocks and dates. A factor model the server no longer offers falls back to the default.",
        "If the request fails, it keeps the message to show instead.",
      ],
    },
  },
  "state.signIn": {
    spec: {
      name: "AuthProvider · signIn",
      file: `${FRONTEND}/auth/AuthContext.tsx`,
      start: "signIn: async (email, password) => {",
    },
    explain: {
      summary: "Signs in and keeps the session.",
      steps: [
        "Starts a new “generation”, so an older answer that arrives late cannot overwrite this one.",
        "Sends the username (or email) and password with api.signIn.",
        "Makes the session it gets back the current one, with apply().",
      ],
    },
  },
  "state.openReviewLink": {
    spec: {
      name: "AuthProvider · openReviewLink",
      file: `${FRONTEND}/auth/AuthContext.tsx`,
      start: "openReviewLink: async (token) => {",
    },
    explain: {
      summary: "Exchanges a reviewer link’s token for a session.",
      steps: [
        "Starts a new “generation”, so an older answer that arrives late cannot overwrite this one.",
        "Sends the token with api.openReviewLink.",
        "Makes the reviewer session it gets back the current one, with apply().",
      ],
    },
  },
  "state.apply": {
    spec: {
      name: "AuthProvider · apply",
      file: `${FRONTEND}/auth/AuthContext.tsx`,
      start: "const apply = useCallback((next: Session | null) => {",
    },
    explain: {
      summary: "Makes a session (or no session) the current one.",
      steps: [
        "Saves it in localStorage, so a reload keeps the user signed in.",
        "Gives the token to the API client, which adds it to every later request.",
        "Updates the sign-in state: the app opens, or the sign-in page shows.",
      ],
    },
  },
  "state.restore": {
    spec: {
      name: "AuthProvider · restore the session",
      file: `${FRONTEND}/auth/AuthContext.tsx`,
      start: "useEffect(() => {",
    },
    explain: {
      summary:
        "Runs once, when the app loads: is there a session from last time, and is it still valid?",
      steps: [
        "Registers signOut as what to do when the server answers 401 (not signed in).",
        "Reads the stored session. If there is none, or it has expired, the sign-in page shows.",
        "Otherwise it sets the stored token and asks the server who it belongs to, with api.me().",
        "A valid answer opens the app with the user’s current details; an error signs out.",
      ],
    },
  },
  "state.readStoredSession": {
    spec: {
      name: "readStoredSession",
      file: `${FRONTEND}/auth/AuthContext.tsx`,
      start: "function readStoredSession(): Session | null {",
    },
    explain: {
      summary: "The session saved by the last visit, if it has not expired.",
      steps: [
        "Reads equities.session from localStorage.",
        "Returns it only while its expiry time is still in the future.",
        "Storage that is unavailable or unreadable counts as no session.",
      ],
    },
  },
  "client.request": {
    spec: {
      name: "request",
      file: `${FRONTEND}/api/client.ts`,
      start: "async function request<T>(",
    },
    explain: {
      summary:
        "The one function that talks to the server: every request of the app goes through it.",
      steps: [
        "Builds the headers: JSON in and out, and Authorization: Bearer <token> once the user is signed in.",
        "Sends the request with fetch to BASE_URL + path. In production BASE_URL is the API’s HTTPS address; in development it is empty, and Vite forwards /api to the local server.",
        "A network failure becomes the message “Cannot reach the server.”",
        "An error status becomes an ApiError carrying the server’s own message. A 401 while signed in signs the user out.",
        "Otherwise it returns the JSON answer, typed as the caller expects.",
      ],
    },
  },
  "client.analyse": {
    spec: {
      name: "api.analyse",
      file: `${FRONTEND}/api/client.ts`,
      start: "analyse: (body: AnalysisRequest) =>",
      end: "analyse: (body: AnalysisRequest) =>",
    },
    explain: {
      summary: "POST /api/analysis, with the inputs as the JSON body.",
      steps: [
        "A one-line wrapper: it fixes the method, the path and the type of the answer (Analysis), and hands everything else to request().",
      ],
    },
  },
  "client.signIn": {
    spec: {
      name: "api.signIn",
      file: `${FRONTEND}/api/client.ts`,
      start: "signIn: (email: string, password: string) =>",
      end: 'request<Session>("POST", "/api/auth/sign-in"',
    },
    explain: {
      summary: "POST /api/auth/sign-in, with {email, password} as the JSON body.",
      steps: ["The answer is a Session: the access token, its expiry time and the user."],
    },
  },
  "client.openReviewLink": {
    spec: {
      name: "api.openReviewLink",
      file: `${FRONTEND}/api/client.ts`,
      start: "openReviewLink: (token: string) =>",
      end: "openReviewLink: (token: string) =>",
    },
    explain: {
      summary: "POST /api/auth/review, with the link’s token as the JSON body.",
      steps: ["The answer is a Session for the reviewer."],
    },
  },
  "client.me": {
    spec: {
      name: "api.me",
      file: `${FRONTEND}/api/client.ts`,
      start: "me: () => request<User>",
      end: "me: () => request<User>",
    },
    explain: {
      summary: "GET /api/auth/me: who the stored token belongs to.",
      steps: [
        "It sends no body; the token travels in the Authorization header that request() adds.",
      ],
    },
  },
  "client.meta": {
    spec: {
      name: "api.meta",
      file: `${FRONTEND}/api/client.ts`,
      start: "meta: () => request<Meta>",
      end: "meta: () => request<Meta>",
    },
    explain: {
      summary: "GET /api/meta: the defaults, the factor models and the limits.",
      steps: ["The answer is typed as Meta, mirrored from the server’s MetaOut schema."],
    },
  },
  "client.source": {
    spec: {
      name: "api.source",
      file: `${FRONTEND}/api/client.ts`,
      start: "source: (topic: CodeTopic) =>",
      end: "source: (topic: CodeTopic) =>",
    },
    explain: {
      summary: "GET /api/source/{topic}: the server’s own code for one step of the analysis.",
      steps: ["The topic is part of the path, for example /api/source/gmvp."],
    },
  },

  // ------------------------------------------------------------------ the API: endpoints
  "router.analysisPrefix": {
    spec: {
      name: "router",
      file: `${API}/routers/analysis.py`,
      start: 'router = APIRouter(prefix="/api/analysis"',
      end: 'router = APIRouter(prefix="/api/analysis"',
    },
    explain: {
      summary:
        'Every endpoint in this file lives under /api/analysis, so @router.post("") below answers POST /api/analysis.',
      steps: [],
    },
  },
  "router.analyse": {
    spec: { name: "analyse", file: `${API}/routers/analysis.py`, start: "def analyse(" },
    explain: {
      summary: "The endpoint behind POST /api/analysis.",
      steps: [
        "Before this code runs, FastAPI checks the JSON body against AnalysisRequest (tickers, start, end, factor model); a malformed body is answered with 422.",
        "It also prepares what the endpoint asks for: the signed-in user (from the token), a database session and the price store.",
        "Refuses more stocks than the limit (settings.max_tickers, 30).",
        "Runs the whole analysis with run_analysis. Inputs that cannot give a meaningful answer, such as too few days, raise PortfolioInputError, which the app answers with 422 and the reason.",
        "Saves an AnalysisRun row (who asked for what, and the headline numbers) and an audit event. Both are committed when the request succeeds.",
        "Returns the analysis with the run’s id; FastAPI turns it into JSON.",
      ],
    },
  },
  "router.authPrefix": {
    spec: {
      name: "router",
      file: `${API}/routers/auth.py`,
      start: 'router = APIRouter(prefix="/api/auth"',
      end: 'router = APIRouter(prefix="/api/auth"',
    },
    explain: {
      summary: "Every endpoint in this file lives under /api/auth.",
      steps: [],
    },
  },
  "router.signIn": {
    spec: { name: "sign_in", file: `${API}/routers/auth.py`, start: "def sign_in(" },
    explain: {
      summary: "The endpoint behind POST /api/auth/sign-in.",
      steps: [
        "Lower-cases the username or email and looks the user up.",
        "Checks the password against the stored bcrypt hash. For an unknown user it checks a decoy hash, so the response time does not reveal which accounts exist.",
        "A wrong username or password: records sign_in_failed, commits it at once, and answers 401.",
        "Otherwise it records sign_in and opens a session with _open_session.",
      ],
    },
  },
  "router.openSession": {
    spec: { name: "_open_session", file: `${API}/routers/auth.py`, start: "def _open_session(" },
    explain: {
      summary: "Starts a session for a user.",
      steps: [
        "Signs an access token that says who the user is and what role they have, valid for settings.access_token_hours (12 by default).",
        "Records the time of this sign-in on the user.",
        "Returns the token, the moment it expires and the user.",
      ],
    },
  },
  "router.openReviewLink": {
    spec: {
      name: "open_review_link",
      file: `${API}/routers/auth.py`,
      start: "def open_review_link(",
    },
    explain: {
      summary: "The endpoint behind POST /api/auth/review.",
      steps: [
        "Decodes the link’s token, which must be a review token. A bad or expired link records review_link_rejected and answers 401.",
        "Finds the reviewer by the email written in the link, or by a placeholder email made from their name.",
        "On first use it creates the reviewer’s account, with the reviewer role and no password.",
        "Records review_link_used and opens a session with _open_session.",
      ],
    },
  },
  "router.whoAmI": {
    spec: { name: "who_am_i", file: `${API}/routers/auth.py`, start: "def who_am_i(" },
    explain: {
      summary: "The endpoint behind GET /api/auth/me.",
      steps: [
        "Its real work is done by get_current_user: a valid token gives the user, anything else a 401.",
        "Returns the user: id, email, name and role.",
      ],
    },
  },
  "router.systemPrefix": {
    spec: {
      name: "router",
      file: `${API}/routers/system.py`,
      start: 'router = APIRouter(prefix="/api"',
      end: 'router = APIRouter(prefix="/api"',
    },
    explain: {
      summary: "The endpoints in this file live directly under /api.",
      steps: [],
    },
  },
  "router.meta": {
    spec: { name: "meta", file: `${API}/routers/system.py`, start: "def meta(" },
    explain: {
      summary: "The endpoint behind GET /api/meta.",
      steps: [
        "Needs a signed-in user: dependencies=[Depends(get_current_user)] in its decorator.",
        "For each factor model (FF5 only) it loads the factor table, to report the factors and the first and last day of the data.",
        "Adds the defaults (stocks, dates, λ), the limits and the conventions: 252 trading days a year and 95% Value-at-Risk.",
      ],
    },
  },
  "router.sourcePrefix": {
    spec: {
      name: "router",
      file: `${API}/routers/source.py`,
      start: 'router = APIRouter(prefix="/api/source"',
      end: 'router = APIRouter(prefix="/api/source"',
    },
    explain: {
      summary:
        "Every endpoint here lives under /api/source and needs a signed-in user: the dependency is set once, for the whole router.",
      steps: [],
    },
  },
  "router.source": {
    spec: { name: "source", file: `${API}/routers/source.py`, start: "def source(topic: str)" },
    explain: {
      summary: "The endpoint behind GET /api/source/{topic}.",
      steps: [
        "An unknown topic is answered with 404 and the list of valid topics.",
        "Otherwise it returns code_for(topic).",
      ],
    },
  },
  "source.codeFor": {
    spec: { name: "code_for", file: `${API}/source_code.py`, start: "def code_for(" },
    explain: {
      summary: "The source of the functions behind one topic, read from the running server.",
      steps: [
        "Each topic names the engine functions that compute one step of the analysis.",
        "inspect.getsourcelines reads each function’s code and first line number from the server’s own files, so the window shows exactly the code that ran.",
        "@cache keeps the answer, so each topic is read once per process.",
      ],
    },
  },

  // ------------------------------------------------------------------ the API: shared parts
  "deps.getCurrentUser": {
    spec: {
      name: "get_current_user",
      file: `${API}/dependencies.py`,
      start: "def get_current_user(",
    },
    explain: {
      summary: "Runs before every protected endpoint: who sent this request?",
      steps: [
        "No Authorization header: answers 401, “Please sign in.”",
        "Decodes the Bearer token with the server’s secret key and checks that it is an access token.",
        "An invalid or expired token: 401 with the reason.",
        "Loads the user from the users table; an account that no longer exists: 401.",
        "Hands the user to the endpoint.",
      ],
    },
  },
  "security.decodeToken": {
    spec: { name: "decode_token", file: `${API}/security.py`, start: "def decode_token(" },
    explain: {
      summary: "Checks a token and returns what it says.",
      steps: [
        "Verifies the signature (HS256, with the server’s secret key), so nobody can forge or edit a token.",
        "Rejects an expired token: “This link or session has expired.”",
        "Rejects a token of the wrong kind, so a reviewer link cannot be used as a session token, or the other way round.",
      ],
    },
  },
  "security.verifyPassword": {
    spec: { name: "verify_password", file: `${API}/security.py`, start: "def verify_password(" },
    explain: {
      summary: "Does the password match the stored hash?",
      steps: [
        "bcrypt hashes the password with the salt stored inside the hash and compares the results.",
        "Accounts without a password (reviewers) never match.",
        "A malformed hash, or a password longer than bcrypt accepts, counts as no match.",
      ],
    },
  },
  "security.createAccessToken": {
    spec: {
      name: "create_access_token",
      file: `${API}/security.py`,
      start: "def create_access_token(",
    },
    explain: {
      summary: "A signed access token (a JWT).",
      steps: [
        "Its claims: the user’s id (sub) and role, its kind (access), when it was issued and when it expires, and a random id.",
        "Signed with the server’s secret key, so only the server can create or change one.",
        "Returns the token and the moment it expires.",
      ],
    },
  },
  "audit.recordEvent": {
    spec: { name: "record_event", file: `${API}/audit.py`, start: "def record_event(" },
    explain: {
      summary: "Adds an entry to the audit trail.",
      steps: [
        "Records what happened (sign_in, analysis_run, …), who did it, a small detail and the client’s IP address.",
        "It joins the request’s transaction, so it is saved together with the request’s other changes.",
        "Passwords and tokens are never recorded.",
      ],
    },
  },
  "db.sessionScope": {
    spec: { name: "session_scope", file: `${API}/database.py`, start: "def session_scope(" },
    explain: {
      summary: "One database session per request.",
      steps: [
        "The endpoint’s changes, here the run and its audit event, are committed only when the endpoint succeeds.",
        "On an error everything is rolled back, so a failed request leaves nothing half-saved.",
        "The session is always closed at the end.",
      ],
    },
  },
  "models.User": {
    spec: { name: "User", file: `${API}/models.py`, start: "class User(Base):" },
    explain: {
      summary: "The users table.",
      steps: [
        "email (unique), name, role (analyst, reviewer or admin), the bcrypt password_hash, created_at and last_sign_in_at.",
        "Reviewers have no password: they sign in with a link.",
      ],
    },
  },
  "models.PriceRecord": {
    spec: { name: "PriceRecord", file: `${API}/models.py`, start: "class PriceRecord(Base):" },
    explain: {
      summary: "The prices table: one adjusted close price per ticker and day.",
      steps: [
        "The primary key is (ticker, date), so each price is stored once.",
        "adj_close is the split- and dividend-adjusted closing price.",
      ],
    },
  },
  "models.AnalysisRun": {
    spec: { name: "AnalysisRun", file: `${API}/models.py`, start: "class AnalysisRun(Base):" },
    explain: {
      summary: "The analysis_runs table: one row per analysis.",
      steps: [
        "Who asked and when, the tickers, the dates, the factor model, the number of days, and a summary (the GMVP’s volatility and expected return).",
      ],
    },
  },
  "models.AuditEvent": {
    spec: { name: "AuditEvent", file: `${API}/models.py`, start: "class AuditEvent(Base):" },
    explain: {
      summary: "The audit_events table.",
      steps: ["When, who (if known), the action, a JSON detail and the IP address."],
    },
  },

  // ------------------------------------------------------------------ the analysis service
  "service.runAnalysis": {
    spec: { name: "run_analysis", file: `${API}/analysis.py`, start: "def run_analysis(" },
    explain: {
      summary: "The whole analysis for one request, in four steps.",
      steps: [
        "Data: fetch_returns gives the aligned daily simple returns, from prices in the database or, when they are missing, from Yahoo Finance.",
        "Estimates: _estimate computes μ and Σ from the simple returns, and B from the log returns.",
        "Portfolios: 600 random portfolios for the frontier chart, the GMVP, the Mean-Variance portfolio for every λ, a Minimum-Norm portfolio for every factor, and equal weight as a benchmark.",
        "Response: every number the interface shows, and every portfolio with its checks.",
      ],
    },
  },
  "service.estimate": {
    spec: { name: "_estimate", file: `${API}/analysis.py`, start: "def _estimate(" },
    explain: {
      summary: "The estimates every portfolio is built from.",
      steps: [
        "μ and Σ from the daily simple returns, with estimate_moments.",
        "Checks how close Σ is to singular, and adds a notice when it is.",
        "B from the factor regressions, with estimate_factor_loadings.",
        "Collects every notice for the response.",
      ],
    },
  },
  "service.gmvp": {
    spec: { name: "_gmvp", file: `${API}/analysis.py`, start: "def _gmvp(" },
    explain: {
      summary: "The GMVP and its checks, ready for the response.",
      steps: [
        "Calls gmvp_solution(Σ).",
        "Adds the intermediate steps (the raw weights Σ⁻¹1 and their total) for the code window.",
        "Checks it: the weights sum to 1, every stock adds the same marginal risk, and none of the 600 random portfolios has a lower risk.",
      ],
    },
  },
  "service.meanVariance": {
    spec: { name: "_mean_variance", file: `${API}/analysis.py`, start: "def _mean_variance(" },
    explain: {
      summary: "The Mean-Variance portfolio for 81 values of λ.",
      steps: [
        "Solves once, with mean_variance_family(μ, Σ).",
        "Takes w(λ) for 81 values of λ from 1 to 10,000, evenly spaced on a log scale, and checks each one: fully invested, optimal (μ − λΣw equals γ for every stock), and on the efficient frontier.",
        "Marks the λ closest to the default, 10, as the one shown first.",
      ],
    },
  },
  "service.minNorm": {
    spec: { name: "_min_norm", file: `${API}/analysis.py`, start: "def _min_norm(" },
    explain: {
      summary: "A Minimum-Norm portfolio for each of the five factors.",
      steps: [
        "Calls min_norm_solution(B, k) for k = 0 … 4, so switching the target factor in the interface needs no new request.",
        "Adds the steps (BBᵀ and ν) and the checks: exposure 1 to factor k, 0 to the others, and the smallest such portfolio.",
      ],
    },
  },
  "service.metrics": {
    spec: {
      name: "_Estimates.metrics",
      file: `${API}/analysis.py`,
      start: "def metrics(self, w: np.ndarray) -> MetricsOut:",
    },
    explain: {
      summary: "One portfolio’s measures, in the form the response needs.",
      steps: [
        "Calls portfolio_metrics with the weights, the returns, μ, Σ and the daily risk-free rate.",
        "A Sharpe ratio that cannot be computed is sent as null.",
      ],
    },
  },

  // ------------------------------------------------------------------ the engine: data
  "engine.fetchReturns": {
    spec: { name: "fetch_returns", file: `${ENGINE}/returns.py`, start: "def fetch_returns(" },
    explain: {
      summary: "From tickers and dates to a clean table of daily simple returns.",
      steps: [
        "Cleans the tickers and checks the dates. An end date in the future is capped at today, with a notice.",
        "Gets the prices with _refresh_missing: from the database, downloading only what is missing.",
        "Drops tickers that returned no data, with a notice; if none is left, that is an error.",
        "_align_and_convert keeps the days on which every stock has a price and computes the returns.",
        "_check_sample_size refuses samples that are too small.",
        "Returns a ReturnsSample: the returns, the prices in the window and the notices for the user.",
      ],
    },
  },
  "engine.refreshMissing": {
    spec: {
      name: "_refresh_missing",
      file: `${ENGINE}/returns.py`,
      start: "def _refresh_missing(",
    },
    explain: {
      summary: "Reads the saved prices, and downloads only what the database lacks.",
      steps: [
        "Reads every requested ticker from the price store (the prices table).",
        "A ticker is missing when it is not stored, or when its stored history does not cover the requested dates.",
        "Nothing missing: it returns the stored prices, and Yahoo Finance is not contacted at all.",
        "Otherwise it downloads the missing tickers over the requested dates joined with what is already stored, so a refresh never shortens a history.",
        "Saves the downloaded tickers, replacing their whole history, and merges them with the stored ones.",
        "Tickers that came back empty are reported as invalid.",
      ],
    },
  },
  "engine.download": {
    spec: {
      name: "download_adjusted_close",
      file: `${ENGINE}/prices.py`,
      start: "def download_adjusted_close(",
    },
    explain: {
      summary:
        "Downloads adjusted close prices from Yahoo Finance with yfinance. In _refresh_missing it is the `source` the API passed in.",
      steps: [
        "Calls yf.download once for all the missing tickers, over HTTPS.",
        "auto_adjust=True makes “Close” the split- and dividend-adjusted price.",
        "yfinance treats the end date as exclusive, so one day is added to include it.",
        "Tickers that come back empty (invalid or delisted) are dropped; the caller reports them.",
        "Silences yfinance’s own messages and warnings, which are not about the user’s data.",
      ],
    },
  },
  "store.read": {
    spec: {
      name: "DatabasePriceStore.read",
      file: `${API}/price_store.py`,
      start: "def read(self, tickers: Sequence[str]) -> pd.DataFrame:",
    },
    explain: {
      summary: "SELECT the saved prices of the requested tickers.",
      steps: [
        "Selects ticker, date and adj_close from the prices table for those tickers.",
        "Uses its own short database session.",
        "Turns the rows into a table: one row per date, one column per ticker, in the requested order.",
      ],
    },
  },
  "store.replace": {
    spec: {
      name: "DatabasePriceStore.replace",
      file: `${API}/price_store.py`,
      start: "def replace(self, prices: pd.DataFrame) -> None:",
    },
    explain: {
      summary: "Saves freshly downloaded prices.",
      steps: [
        "Deletes the stored rows of the downloaded tickers and inserts the new ones, in one transaction.",
        "Replacing a ticker’s whole history keeps all its prices on one adjustment basis: a split or a dividend changes every earlier adjusted price.",
        "If another request saved the same ticker at the same moment, it keeps that request’s rows; this request already holds the prices in memory.",
      ],
    },
  },
  "engine.alignAndConvert": {
    spec: {
      name: "_align_and_convert",
      file: `${ENGINE}/returns.py`,
      start: "def _align_and_convert(",
    },
    explain: {
      summary: "The requested window, on common days, as daily simple returns.",
      steps: [
        "Keeps the requested dates and the valid tickers. A ticker with no prices in the window is removed, with a notice.",
        "Needs at least 2 stocks with data.",
        "Simple returns r = P_t / P_{t−1} − 1, only where both prices exist, so no return is ever made up across a gap.",
        "Keeps only the days on which every stock has a return.",
        "Adds a notice when the sample starts later because one stock has a shorter history.",
      ],
    },
  },
  "engine.checkSampleSize": {
    spec: {
      name: "_check_sample_size",
      file: `${ENGINE}/returns.py`,
      start: "def _check_sample_size(",
    },
    explain: {
      summary: "Refuses samples too small for an invertible covariance matrix.",
      steps: [
        "Fewer than 60 trading days: an error asking for a longer period.",
        "No more days than stocks: Σ would be singular, so an error asks for a longer period or fewer stocks.",
        "The user sees either message, sent back as a 422 answer.",
      ],
    },
  },

  // ------------------------------------------------------------------ the engine: estimates
  "engine.estimateMoments": {
    spec: {
      name: "estimate_moments",
      file: `${ENGINE}/estimation.py`,
      start: "def estimate_moments(",
    },
    explain: {
      summary: "The sample mean vector μ and covariance matrix Σ of the daily returns.",
      steps: [
        "Refuses missing values, and fewer than 2 days.",
        "μ: the average daily return of each stock.",
        "Σ: the sample covariance matrix, divided by T − 1 (unbiased).",
        "Both stay daily; the interface annualises them only for display.",
      ],
    },
  },
  "engine.estimateFactorLoadings": {
    spec: {
      name: "estimate_factor_loadings",
      file: `${ENGINE}/factors.py`,
      start: "def estimate_factor_loadings(",
    },
    explain: {
      summary: "B: each stock’s loading on each of the five Fama-French factors.",
      steps: [
        "Loads the FF5 factor table and keeps the days that are both in the returns and in the factor file.",
        "Converts to daily log returns, ln(1 + r). RF is not subtracted, as the professor asked.",
        "One least-squares regression per stock: its log return on an intercept and the five factors.",
        "B is the 5 × N matrix of slopes (row k holds every stock’s loading on factor k). It also keeps α, robust t-statistics and R².",
        "Adds a notice when the factor file ends before the chosen end date.",
      ],
    },
  },
  "engine.loadFactors": {
    spec: { name: "load_factors", file: `${ENGINE}/factors.py`, start: "def load_factors(" },
    explain: {
      summary: "The daily factor table of a model, with the risk-free rate.",
      steps: [
        "Gets the table from _load_factors_cached, so the file is read once per process.",
        "Returns a copy of the columns needed (the five factors and RF), so no caller can change the cached table.",
      ],
    },
  },
  "engine.loadFactorsCached": {
    spec: {
      name: "_load_factors_cached",
      file: `${ENGINE}/factors.py`,
      start: "def _load_factors_cached(",
    },
    explain: {
      summary: "Reads the factor file once; @lru_cache keeps the table in memory.",
      steps: [
        "The file is data/factors/F-F_Research_Data_5_Factors_2x3_daily.csv, from Kenneth French’s data library, copied into the API’s container image.",
        "Each of the two API worker processes reads it once, the first time it is needed.",
      ],
    },
  },
  "engine.readFrenchCsv": {
    spec: {
      name: "read_french_daily_csv",
      file: `${ENGINE}/factors.py`,
      start: "def read_french_daily_csv(",
    },
    explain: {
      summary: "Parses one of Kenneth French’s daily CSV files.",
      steps: [
        "Skips the lines of text at the top, down to the header row that contains Mkt-RF.",
        "Reads one row per day (the date as YYYYMMDD, then the values) and stops where the table ends.",
        "Converts percent to decimals and indexes the table by date.",
      ],
    },
  },

  // ------------------------------------------------------------------ the engine: portfolios
  "engine.randomPortfolios": {
    spec: {
      name: "random_portfolios",
      file: `${ENGINE}/frontier.py`,
      start: "def random_portfolios(",
    },
    explain: {
      summary: "600 random fully invested portfolios: the cloud of points on the frontier chart.",
      steps: [
        "Each one is equal weight plus random noise that sums to zero, so its weights still sum to 1.",
        "The size of the noise varies from one portfolio to the next, from near-equal mixes to bold bets.",
        "Returns each portfolio’s daily expected return wᵀμ and variance wᵀΣw.",
        "A fixed seed draws the same cloud every time.",
      ],
    },
  },
  "engine.gmvpSolution": {
    spec: { name: "gmvp_solution", file: `${ENGINE}/portfolios.py`, start: "def gmvp_solution(" },
    explain: {
      summary: "w = Σ⁻¹1 / 1ᵀΣ⁻¹1, without ever inverting Σ.",
      steps: [
        "Checks that Σ is a usable covariance matrix.",
        "Solves Σx = 1: one linear solve.",
        "Divides x by its total, 1ᵀΣ⁻¹1, so the weights sum to 1.",
      ],
    },
  },
  "engine.meanVarianceFamily": {
    spec: {
      name: "mean_variance_family",
      file: `${ENGINE}/portfolios.py`,
      start: "def mean_variance_family(",
    },
    explain: {
      summary: "Two linear solves give every Mean-Variance portfolio at once.",
      steps: [
        "Solves Σx = 1 and Σy = μ.",
        "Computes A = 1ᵀΣ⁻¹μ, B = μᵀΣ⁻¹μ, C = 1ᵀΣ⁻¹1 and D = BC − A².",
        "Keeps the GMVP, x / C, and the tilt, y − (A/C)·x: a zero-cost long-short portfolio.",
      ],
    },
  },
  "engine.mvWeights": {
    spec: {
      name: "MeanVarianceFamily.weights",
      file: `${ENGINE}/portfolios.py`,
      start: "def weights(self, lam: float) -> np.ndarray:",
    },
    explain: {
      summary: "w(λ) = (1/λ)·Σ⁻¹(μ − γ1), written as GMVP + tilt / λ.",
      steps: [
        "The guideline’s formula, with γ = (A − λ)/C, which makes the weights add up to 1 for every λ.",
        "As λ grows the tilt fades, and w(λ) approaches the GMVP.",
      ],
    },
  },
  "engine.minNormSolution": {
    spec: {
      name: "min_norm_solution",
      file: `${ENGINE}/portfolios.py`,
      start: "def min_norm_solution(",
    },
    explain: {
      summary:
        "w = Bᵀ(BBᵀ)⁻¹e_k: the smallest wᵀw with exposure 1 to factor k and 0 to the other factors.",
      steps: [
        "Checks B (K × N, with at least as many stocks as factors) and k.",
        "Forms the Gram matrix BBᵀ (K × K), and refuses it if the loadings are collinear.",
        "Solves (BBᵀ)ν = e_k.",
        "Returns w = Bᵀν. These weights need not sum to 1.",
      ],
    },
  },
  "engine.portfolioMetrics": {
    spec: {
      name: "portfolio_metrics",
      file: `${ENGINE}/metrics.py`,
      start: "def portfolio_metrics(",
    },
    explain: {
      summary: "The in-sample measures of one portfolio.",
      steps: [
        "Expected return wᵀμ and volatility √(wᵀΣw), annualised with 252 trading days.",
        "Sharpe ratio: the return above the risk-free rate on the money invested, divided by the volatility.",
        "Historical 95% Value-at-Risk and Expected Shortfall, from the portfolio’s daily returns.",
        "Maximum drawdown, gross leverage, net exposure and the number of short positions.",
      ],
    },
  },
} satisfies Record<string, BlockEntry>;

export type BlockId = keyof typeof BLOCKS;
