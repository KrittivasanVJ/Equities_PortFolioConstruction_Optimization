/**
 * The detailed diagram: every request the interface makes, as the calls it sets off.
 *
 * A flow is one request, drawn as a sequence diagram: one column (lane) per layer of the
 * application, one arrow per call, top to bottom in the order they happen. Every call names
 * the line that makes it (`caller`: the block and a piece of text on that line) and the code
 * that handles it (`callee`). `flows.test.ts` checks that every one of those lines exists.
 */
import type { BlockId } from "./blocks";

export type ZoneId = "browser" | "server" | "internet";

export const ZONES: Record<ZoneId, string> = {
  browser: "In the browser",
  server: "On the server · AWS EC2",
  internet: "Internet",
};

export type LaneId =
  "page" | "state" | "client" | "router" | "service" | "engine" | "file" | "db" | "yahoo";

export interface Lane {
  id: LaneId;
  zone: ZoneId;
  name: string;
  /** What the lane is made of, e.g. "client.ts". */
  detail: string;
}

/** Left to right: the order of the columns in every flow (unused lanes are left out). */
export const LANES: Lane[] = [
  { id: "page", zone: "browser", name: "Page", detail: "React components" },
  { id: "state", zone: "browser", name: "State", detail: "Auth / Analysis context" },
  { id: "client", zone: "browser", name: "API client", detail: "client.ts" },
  { id: "router", zone: "server", name: "Endpoint", detail: "FastAPI routers" },
  { id: "service", zone: "server", name: "Analysis", detail: "analysis.py" },
  { id: "engine", zone: "server", name: "Engine", detail: "portfolio_lib" },
  { id: "file", zone: "server", name: "Factor file", detail: "FF5 daily CSV" },
  { id: "db", zone: "server", name: "PostgreSQL", detail: "4 tables" },
  { id: "yahoo", zone: "internet", name: "Yahoo Finance", detail: "via yfinance" },
];

/** Where a call is made: a block, and a piece of text on the line that makes the call. */
export interface CallSite {
  block: BlockId;
  line: string;
}

export interface Call {
  /** "request": an HTTP request from the browser to the API; "call": anything else. */
  kind: "call" | "request";
  from: LaneId;
  to: LaneId;
  /** As it is written in the code, e.g. "fetch_returns(tickers, start, end, …)". */
  label: string;
  /** What it does, in a few words. */
  caption: string;
  /** Where the call is made, outermost first. */
  caller: CallSite[];
  /** The code that handles it, in the order it runs. */
  callee: BlockId[];
}

/** An answer travelling back (drawn dashed, not numbered). */
export interface Reply {
  kind: "reply";
  from: LaneId;
  to: LaneId;
  label: string;
  caption: string;
}

/** A heading between groups of calls. */
export interface Phase {
  kind: "phase";
  title: string;
}

export type FlowItem = Call | Reply | Phase;

export interface Flow {
  id: string;
  /** What the user does, e.g. "Build the portfolios". */
  name: string;
  method: "GET" | "POST";
  path: string;
  /** Where the flow starts in the interface. */
  trigger: string;
  summary: string;
  items: FlowItem[];
}

const phase = (title: string): Phase => ({ kind: "phase", title });

export const FLOWS: Flow[] = [
  {
    id: "analysis",
    name: "Build the portfolios",
    method: "POST",
    path: "/api/analysis",
    trigger: "Step 2 · the “Build the portfolios” button",
    summary:
      "One request does all the work: it gets the prices, estimates μ, Σ and B, builds every portfolio for every λ and every factor, and saves the run. Switching portfolios afterwards needs no new request.",
    items: [
      phase("In the browser"),
      {
        kind: "call",
        from: "page",
        to: "state",
        label: "run()",
        caption: "The button starts the analysis",
        caller: [{ block: "page.periodBuild", line: 'if (await run()) navigate("/step/3");' }],
        callee: ["state.run"],
      },
      {
        kind: "call",
        from: "state",
        to: "client",
        label: "api.analyse(inputs)",
        caption: "The tickers, dates and factor model",
        caller: [{ block: "state.run", line: "const analysis = await api.analyse(requested);" }],
        callee: ["client.analyse", "client.request"],
      },
      phase("Over HTTPS to the server"),
      {
        kind: "request",
        from: "client",
        to: "router",
        label: "POST /api/analysis",
        caption: "JSON body and Bearer token, through Caddy",
        caller: [{ block: "client.request", line: "await fetch(" }],
        callee: ["router.analysisPrefix", "router.analyse"],
      },
      {
        kind: "call",
        from: "router",
        to: "router",
        label: "get_current_user()",
        caption: "Checks the sign-in token",
        caller: [{ block: "router.analyse", line: "user: CurrentUser," }],
        callee: ["deps.getCurrentUser", "security.decodeToken"],
      },
      {
        kind: "call",
        from: "router",
        to: "service",
        label: "run_analysis(body, store, source)",
        caption: "Runs the whole analysis",
        caller: [
          {
            block: "router.analyse",
            line: "result = run_analysis(body, store, request.app.state.price_source)",
          },
        ],
        callee: ["service.runAnalysis"],
      },
      phase("Prices and returns"),
      {
        kind: "call",
        from: "service",
        to: "engine",
        label: "fetch_returns(tickers, start, end, …)",
        caption: "From tickers to daily returns",
        caller: [{ block: "service.runAnalysis", line: "sample = pl.fetch_returns(" }],
        callee: ["engine.fetchReturns"],
      },
      {
        kind: "call",
        from: "engine",
        to: "engine",
        label: "_refresh_missing(…)",
        caption: "Which prices are missing?",
        caller: [{ block: "engine.fetchReturns", line: "prices, invalid = _refresh_missing(" }],
        callee: ["engine.refreshMissing"],
      },
      {
        kind: "call",
        from: "engine",
        to: "db",
        label: "store.read(tickers)",
        caption: "SELECT the saved prices",
        caller: [{ block: "engine.refreshMissing", line: "stored = store.read(tickers)" }],
        callee: ["store.read", "models.PriceRecord"],
      },
      {
        kind: "call",
        from: "engine",
        to: "yahoo",
        label: "download_adjusted_close(need, …)",
        caption: "Only what the database lacks",
        caller: [{ block: "engine.refreshMissing", line: "fresh = source(need, first, last)" }],
        callee: ["engine.download"],
      },
      {
        kind: "call",
        from: "engine",
        to: "db",
        label: "store.replace(fresh)",
        caption: "Save the new prices",
        caller: [{ block: "engine.refreshMissing", line: "store.replace(fresh)" }],
        callee: ["store.replace"],
      },
      {
        kind: "call",
        from: "engine",
        to: "engine",
        label: "_align_and_convert(…)",
        caption: "Common days, simple returns",
        caller: [{ block: "engine.fetchReturns", line: "= _align_and_convert(" }],
        callee: ["engine.alignAndConvert"],
      },
      {
        kind: "call",
        from: "engine",
        to: "engine",
        label: "_check_sample_size(…)",
        caption: "At least 60 days, more days than stocks",
        caller: [
          { block: "engine.fetchReturns", line: "_check_sample_size(returns, start_ts, end_ts)" },
        ],
        callee: ["engine.checkSampleSize"],
      },
      {
        kind: "reply",
        from: "engine",
        to: "service",
        label: "ReturnsSample",
        caption: "Returns, prices and notices",
      },
      phase("Estimates"),
      {
        kind: "call",
        from: "service",
        to: "service",
        label: "_estimate(sample, factor_model)",
        caption: "The inputs of every portfolio",
        caller: [
          {
            block: "service.runAnalysis",
            line: "estimates = _estimate(sample, request.factor_model)",
          },
        ],
        callee: ["service.estimate"],
      },
      {
        kind: "call",
        from: "service",
        to: "engine",
        label: "estimate_moments(returns)",
        caption: "μ and Σ",
        caller: [
          { block: "service.estimate", line: "mu, Sigma = pl.estimate_moments(sample.returns)" },
        ],
        callee: ["engine.estimateMoments"],
      },
      {
        kind: "call",
        from: "service",
        to: "engine",
        label: "estimate_factor_loadings(returns, model)",
        caption: "B: one regression per stock",
        caller: [
          {
            block: "service.estimate",
            line: "pl.estimate_factor_loadings(sample.returns, factor_model)",
          },
        ],
        callee: ["engine.estimateFactorLoadings"],
      },
      {
        kind: "call",
        from: "engine",
        to: "file",
        label: 'load_factors("ff5")',
        caption: "Read once, then kept in memory",
        caller: [
          {
            block: "engine.estimateFactorLoadings",
            line: "table = load_factors(model) if factors is None else factors",
          },
        ],
        callee: ["engine.loadFactors", "engine.loadFactorsCached", "engine.readFrenchCsv"],
      },
      phase("Portfolios"),
      {
        kind: "call",
        from: "service",
        to: "engine",
        label: "random_portfolios(μ, Σ)",
        caption: "600 portfolios for the frontier chart",
        caller: [
          {
            block: "service.runAnalysis",
            line: "pl.random_portfolios(mu, Sigma, count=RANDOM_PORTFOLIOS)",
          },
        ],
        callee: ["engine.randomPortfolios"],
      },
      {
        kind: "call",
        from: "service",
        to: "engine",
        label: "gmvp_solution(Σ)",
        caption: "Global Minimum-Variance",
        caller: [
          { block: "service.runAnalysis", line: "gmvp = _gmvp(estimates, random_variances)" },
          { block: "service.gmvp", line: "solution = pl.gmvp_solution(estimates.Sigma)" },
        ],
        callee: ["engine.gmvpSolution"],
      },
      {
        kind: "call",
        from: "service",
        to: "engine",
        label: "mean_variance_family(μ, Σ)",
        caption: "Then w(λ) for 81 values of λ",
        caller: [
          { block: "service.runAnalysis", line: "mean_variance = _mean_variance(estimates)" },
          { block: "service.meanVariance", line: "family = pl.mean_variance_family(mu, Sigma)" },
          { block: "service.meanVariance", line: "w = family.weights(lam)" },
        ],
        callee: ["engine.meanVarianceFamily", "engine.mvWeights"],
      },
      {
        kind: "call",
        from: "service",
        to: "engine",
        label: "min_norm_solution(B, k)",
        caption: "Once for each of the five factors",
        caller: [
          { block: "service.runAnalysis", line: "min_norm = _min_norm(estimates)" },
          { block: "service.minNorm", line: "solution = pl.min_norm_solution(B, k)" },
        ],
        callee: ["engine.minNormSolution"],
      },
      {
        kind: "call",
        from: "service",
        to: "engine",
        label: "portfolio_metrics(w, …)",
        caption: "Return, risk, Sharpe, VaR, drawdown",
        caller: [{ block: "service.metrics", line: "m = pl.portfolio_metrics(" }],
        callee: ["engine.portfolioMetrics"],
      },
      {
        kind: "reply",
        from: "service",
        to: "router",
        label: "AnalysisOut",
        caption: "Every portfolio, with its checks",
      },
      phase("Save and answer"),
      {
        kind: "call",
        from: "router",
        to: "db",
        label: "session.add(AnalysisRun) · record_event(…)",
        caption: "The run and the audit trail, committed together",
        caller: [
          { block: "router.analyse", line: "session.add(run)" },
          { block: "router.analyse", line: "record_event(" },
        ],
        callee: ["models.AnalysisRun", "audit.recordEvent", "db.sessionScope"],
      },
      {
        kind: "reply",
        from: "router",
        to: "client",
        label: "200 OK · JSON",
        caption: "Everything, in one answer",
      },
      {
        kind: "reply",
        from: "client",
        to: "state",
        label: "Analysis",
        caption: "Kept for steps 3–6",
      },
    ],
  },
  {
    id: "sign-in",
    name: "Sign in",
    method: "POST",
    path: "/api/auth/sign-in",
    trigger: "The sign-in page · the “Sign in” button",
    summary:
      "A username and password are exchanged for a signed access token, which the browser then sends with every request.",
    items: [
      phase("In the browser"),
      {
        kind: "call",
        from: "page",
        to: "state",
        label: "signIn(email, password)",
        caption: "The form is sent",
        caller: [{ block: "page.signInSubmit", line: "await signIn(email, password);" }],
        callee: ["state.signIn"],
      },
      {
        kind: "call",
        from: "state",
        to: "client",
        label: "api.signIn(email, password)",
        caption: "The username (or email) and password",
        caller: [
          { block: "state.signIn", line: "const next = await api.signIn(email, password);" },
        ],
        callee: ["client.signIn", "client.request"],
      },
      phase("Over HTTPS to the server"),
      {
        kind: "request",
        from: "client",
        to: "router",
        label: "POST /api/auth/sign-in",
        caption: "JSON body, through Caddy",
        caller: [{ block: "client.request", line: "await fetch(" }],
        callee: ["router.authPrefix", "router.signIn"],
      },
      phase("On the server"),
      {
        kind: "call",
        from: "router",
        to: "db",
        label: "select(User).where(User.email == email)",
        caption: "Find the account",
        caller: [
          {
            block: "router.signIn",
            line: "user = session.scalar(select(User).where(User.email == email))",
          },
        ],
        callee: ["models.User"],
      },
      {
        kind: "call",
        from: "router",
        to: "router",
        label: "verify_password(password, hash)",
        caption: "bcrypt",
        caller: [
          {
            block: "router.signIn",
            line: "not verify_password(body.password, user.password_hash)",
          },
        ],
        callee: ["security.verifyPassword"],
      },
      {
        kind: "call",
        from: "router",
        to: "db",
        label: 'record_event(…, "sign_in", …)',
        caption: "The audit trail",
        caller: [
          {
            block: "router.signIn",
            line: 'record_event(session, "sign_in", user, request=request)',
          },
        ],
        callee: ["audit.recordEvent", "models.AuditEvent"],
      },
      {
        kind: "call",
        from: "router",
        to: "router",
        label: "_open_session(user, settings)",
        caption: "Signs an access token",
        caller: [{ block: "router.signIn", line: "return _open_session(user, settings)" }],
        callee: ["router.openSession", "security.createAccessToken"],
      },
      {
        kind: "reply",
        from: "router",
        to: "client",
        label: "200 OK · Session",
        caption: "The token, its expiry and the user",
      },
      {
        kind: "reply",
        from: "client",
        to: "state",
        label: "Session",
        caption: "Back to signIn",
      },
      phase("Back in the browser"),
      {
        kind: "call",
        from: "state",
        to: "state",
        label: "apply(next)",
        caption: "Kept for every later request",
        caller: [
          { block: "state.signIn", line: "if (generation.current === current) apply(next);" },
        ],
        callee: ["state.apply"],
      },
    ],
  },
  {
    id: "review",
    name: "Open a reviewer link",
    method: "POST",
    path: "/api/auth/review",
    trigger: "Opening a link such as /review#<token>",
    summary:
      "The professor’s link carries a signed review token. The server checks it and opens a session with the reviewer role; no password is involved.",
    items: [
      phase("In the browser"),
      {
        kind: "call",
        from: "page",
        to: "state",
        label: "openReviewLink(token)",
        caption: "The token after the # in the link",
        caller: [{ block: "page.reviewEffect", line: "openReviewLink(token)" }],
        callee: ["state.openReviewLink"],
      },
      {
        kind: "call",
        from: "state",
        to: "client",
        label: "api.openReviewLink(token)",
        caption: "The link’s token",
        caller: [
          { block: "state.openReviewLink", line: "const next = await api.openReviewLink(token);" },
        ],
        callee: ["client.openReviewLink", "client.request"],
      },
      phase("Over HTTPS to the server"),
      {
        kind: "request",
        from: "client",
        to: "router",
        label: "POST /api/auth/review",
        caption: "JSON body, through Caddy",
        caller: [{ block: "client.request", line: "await fetch(" }],
        callee: ["router.authPrefix", "router.openReviewLink"],
      },
      phase("On the server"),
      {
        kind: "call",
        from: "router",
        to: "router",
        label: 'decode_token(token, secret, "review")',
        caption: "Signature, expiry and kind",
        caller: [
          {
            block: "router.openReviewLink",
            line: 'claims = decode_token(body.token, settings.secret_key, "review")',
          },
        ],
        callee: ["security.decodeToken"],
      },
      {
        kind: "call",
        from: "router",
        to: "db",
        label: "select(User) · session.add(User)",
        caption: "Find the reviewer, or create them",
        caller: [
          {
            block: "router.openReviewLink",
            line: "user = session.scalar(select(User).where(User.email == email))",
          },
          { block: "router.openReviewLink", line: "session.add(user)" },
        ],
        callee: ["models.User"],
      },
      {
        kind: "call",
        from: "router",
        to: "db",
        label: 'record_event(…, "review_link_used", …)',
        caption: "The audit trail",
        caller: [
          {
            block: "router.openReviewLink",
            line: 'record_event(session, "review_link_used", user, request=request)',
          },
        ],
        callee: ["audit.recordEvent", "db.sessionScope"],
      },
      {
        kind: "call",
        from: "router",
        to: "router",
        label: "_open_session(user, settings)",
        caption: "Signs an access token",
        caller: [{ block: "router.openReviewLink", line: "return _open_session(user, settings)" }],
        callee: ["router.openSession", "security.createAccessToken"],
      },
      {
        kind: "reply",
        from: "router",
        to: "client",
        label: "200 OK · Session",
        caption: "With the reviewer role",
      },
      {
        kind: "reply",
        from: "client",
        to: "state",
        label: "Session",
        caption: "Back to openReviewLink",
      },
      phase("Back in the browser"),
      {
        kind: "call",
        from: "state",
        to: "state",
        label: "apply(next)",
        caption: "Kept for every later request",
        caller: [
          {
            block: "state.openReviewLink",
            line: "if (generation.current === current) apply(next);",
          },
        ],
        callee: ["state.apply"],
      },
    ],
  },
  {
    id: "me",
    name: "Restore the session",
    method: "GET",
    path: "/api/auth/me",
    trigger: "Opening or reloading the app while signed in",
    summary:
      "A reload keeps the user signed in: the stored token is checked with the server before the app opens.",
    items: [
      phase("In the browser"),
      {
        kind: "call",
        from: "state",
        to: "state",
        label: "readStoredSession()",
        caption: "The session saved last time",
        caller: [{ block: "state.restore", line: "const stored = readStoredSession();" }],
        callee: ["state.readStoredSession"],
      },
      {
        kind: "call",
        from: "state",
        to: "client",
        label: "api.me()",
        caption: "Is the token still valid?",
        caller: [{ block: "state.restore", line: ".me()" }],
        callee: ["client.me", "client.request"],
      },
      phase("Over HTTPS to the server"),
      {
        kind: "request",
        from: "client",
        to: "router",
        label: "GET /api/auth/me",
        caption: "Bearer token, through Caddy",
        caller: [{ block: "client.request", line: "await fetch(" }],
        callee: ["router.authPrefix", "router.whoAmI"],
      },
      phase("On the server"),
      {
        kind: "call",
        from: "router",
        to: "router",
        label: "get_current_user()",
        caption: "Checks the token",
        caller: [{ block: "router.whoAmI", line: "def who_am_i(user: CurrentUser) -> UserOut:" }],
        callee: ["deps.getCurrentUser", "security.decodeToken"],
      },
      {
        kind: "call",
        from: "router",
        to: "db",
        label: "session.get(User, id)",
        caption: "Does the account still exist?",
        caller: [
          { block: "deps.getCurrentUser", line: 'user = session.get(User, int(claims["sub"]))' },
        ],
        callee: ["models.User"],
      },
      {
        kind: "reply",
        from: "router",
        to: "client",
        label: "200 OK · User",
        caption: "Or 401: back to the sign-in page",
      },
      {
        kind: "reply",
        from: "client",
        to: "state",
        label: "User",
        caption: "The current account details",
      },
      phase("Back in the browser"),
      {
        kind: "call",
        from: "state",
        to: "state",
        label: "apply({ ...stored, user })",
        caption: "The app opens",
        caller: [{ block: "state.restore", line: "apply({ ...stored, user })" }],
        callee: ["state.apply"],
      },
    ],
  },
  {
    id: "meta",
    name: "Load the settings",
    method: "GET",
    path: "/api/meta",
    trigger: "Once, when the app opens",
    summary:
      "The app asks the server for its defaults, its factor model and its limits, so the browser never hard-codes them.",
    items: [
      phase("In the browser"),
      {
        kind: "call",
        from: "state",
        to: "client",
        label: "api.meta()",
        caption: "Defaults, factors and limits",
        caller: [{ block: "state.loadMeta", line: ".meta()" }],
        callee: ["client.meta", "client.request"],
      },
      phase("Over HTTPS to the server"),
      {
        kind: "request",
        from: "client",
        to: "router",
        label: "GET /api/meta",
        caption: "Bearer token, through Caddy",
        caller: [{ block: "client.request", line: "await fetch(" }],
        callee: ["router.systemPrefix", "router.meta"],
      },
      phase("On the server"),
      {
        kind: "call",
        from: "router",
        to: "router",
        label: "get_current_user()",
        caption: "Checks the token",
        caller: [{ block: "router.meta", line: "dependencies=[Depends(get_current_user)]" }],
        callee: ["deps.getCurrentUser"],
      },
      {
        kind: "call",
        from: "router",
        to: "engine",
        label: "load_factors(model_id)",
        caption: "The factors and the data’s date range",
        caller: [{ block: "router.meta", line: "table = pl.load_factors(model_id)" }],
        callee: ["engine.loadFactors"],
      },
      {
        kind: "call",
        from: "engine",
        to: "file",
        label: "read_french_daily_csv(path)",
        caption: "The first time only; then cached",
        caller: [
          {
            block: "engine.loadFactors",
            line: "table = _load_factors_cached(model, str(data_dir))",
          },
          { block: "engine.loadFactorsCached", line: "return read_french_daily_csv(" },
        ],
        callee: ["engine.readFrenchCsv"],
      },
      {
        kind: "reply",
        from: "router",
        to: "client",
        label: "200 OK · Meta",
        caption: "Defaults, factor model and limits",
      },
      {
        kind: "reply",
        from: "client",
        to: "state",
        label: "Meta",
        caption: "Steps 1 and 2 start from it",
      },
    ],
  },
  {
    id: "source",
    name: "Show the code",
    method: "GET",
    path: "/api/source/{topic}",
    trigger: "Any “Show the code” button",
    summary:
      "A code window asks the running server for its own source, so the code it shows is exactly the code that computed the numbers.",
    items: [
      phase("In the browser"),
      {
        kind: "call",
        from: "page",
        to: "client",
        label: "api.source(topic)",
        caption: "When the window opens",
        caller: [{ block: "page.useSource", line: "api.source(topic).then(" }],
        callee: ["client.source", "client.request"],
      },
      phase("Over HTTPS to the server"),
      {
        kind: "request",
        from: "client",
        to: "router",
        label: "GET /api/source/{topic}",
        caption: "Bearer token, through Caddy",
        caller: [{ block: "client.request", line: "await fetch(" }],
        callee: ["router.sourcePrefix", "router.source"],
      },
      phase("On the server"),
      {
        kind: "call",
        from: "router",
        to: "router",
        label: "get_current_user()",
        caption: "Set once for the whole router",
        caller: [
          { block: "router.sourcePrefix", line: "dependencies=[Depends(get_current_user)]" },
        ],
        callee: ["deps.getCurrentUser"],
      },
      {
        kind: "call",
        from: "router",
        to: "router",
        label: "code_for(topic)",
        caption: "inspect reads the running functions",
        caller: [{ block: "router.source", line: "return code_for(topic)" }],
        callee: ["source.codeFor"],
      },
      {
        kind: "reply",
        from: "router",
        to: "client",
        label: "200 OK · SourceCode",
        caption: "The functions, with their files and line numbers",
      },
      {
        kind: "reply",
        from: "client",
        to: "page",
        label: "SourceCode",
        caption: "Shown in the window’s left half",
      },
    ],
  },
];

/** The calls of a flow, in order (what the numbers in the diagram count). */
export function callsOf(flow: Flow): Call[] {
  return flow.items.filter((item): item is Call => item.kind !== "reply" && item.kind !== "phase");
}

/** The lanes a flow uses, left to right. */
export function lanesOf(flow: Flow): Lane[] {
  const used = new Set<LaneId>();
  for (const item of flow.items) {
    if (item.kind === "phase") continue;
    used.add(item.from);
    used.add(item.to);
  }
  return LANES.filter((lane) => used.has(lane.id));
}
