import { type MouseEvent, type ReactNode, useEffect } from 'react'
import { Roundel } from './Roundel'

const REPO = 'https://github.com/ruyamB/pnpm-signal'

type Section = { id: string; title: string; body: ReactNode }

const Table = ({ head, rows }: { head: string[]; rows: string[][] }) => (
  <div className="paper-table" tabIndex={0} role="region" aria-label={head.join(', ')}>
    <table>
      <thead>
        <tr>
          {head.map((h) => (
            <th key={h}>{h}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r[0]}>
            {r.map((c, i) => (
              <td key={i}>{c}</td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  </div>
)

const Pre = ({ label, children }: { label: string; children: string }) => (
  <pre tabIndex={0} role="region" aria-label={label}>
    {children}
  </pre>
)

const SECTIONS: Section[] = [
  {
    id: 'abstract',
    title: 'Abstract',
    body: (
      <>
        <p>
          Signal is a research desk and paper-trading tool for Indian stocks. It reads news and filings, argues for and against each stock,
          states a probability of beating the Nifty 50 over four weeks, and lets you place a practice bet that you sign with a post-quantum
          key.
        </p>
        <p>
          One rule shapes the design: <strong>models propose, plain code decides.</strong> A language model may read text and write
          arguments. It cannot decide what is trusted, set a number, break a risk limit or place a bet.
        </p>
      </>
    ),
  },
  {
    id: 'threats',
    title: 'Threat model',
    body: (
      <>
        <p>The desk reads text that anyone can publish, so all of it is treated as hostile.</p>
        <Table
          head={['Threat', 'Defence']}
          rows={[
            ['Instructions hidden in a document', 'Scanner removes them before any model reads it'],
            ['A model inventing a source or number', 'Code checks the quote and every number'],
            ['A rumour moving the forecast', 'Source tiers and a corroboration rule'],
            ['Stored evidence edited later', 'Hash chain and Merkle proofs'],
            ['A bet altered, forged or sent twice', 'ML-DSA-65 signature, time window and single-use nonce'],
            ['Forged signatures from a future quantum computer', 'Lattice-based signatures instead of RSA or elliptic curves'],
          ]}
        />
        <p>
          Not defended: a compromised server serving altered page code, a compromised device, theft of both the stored key and its
          passphrase, and eavesdropping by a future quantum computer on today&rsquo;s TLS connection.
        </p>
      </>
    ),
  },
  {
    id: 'architecture',
    title: 'System architecture',
    body: (
      <>
        <Pre label="Architecture diagram">{`news, filings, messages          market prices
          |                              |
   scanner (Rust/Python)                 |
          |                              |
   evidence ledger (SQLite) ----+        |
          |                     |        |
   extractor (model, no tools)  |        |
          |                     |        |
   quote check + trust filter   |        |
          |                     |        |
   accepted facts --------------|---> statistical prior
          |                     |        |
   bull / bear / risk agents    |        |
          |                     |        |
   judge (code) <---------------+--------+
          |
   forecast --> paper portfolio under limits
          |
   dashboard <--- price watch (alerts)
          |
   you sign a bet (browser) --> server verifies --> signed receipt`}</Pre>
        <Table
          head={['Layer', 'Technology']}
          rows={[
            ['Backend', 'Python, FastAPI, Pydantic, SQLite'],
            ['Native core', 'Rust: quote check, scanner, Monte Carlo, each with a Python fallback'],
            ['Signing', 'pq-crystals Dilithium C code, built as a server library and as WebAssembly'],
            ['Models', 'NVIDIA NIM, with offline rules when no key is set'],
            ['Frontend', 'React, TypeScript, Vite'],
            ['Prices', 'Yahoo Finance through yfinance, delayed'],
          ]}
        />
      </>
    ),
  },
  {
    id: 'ingestion',
    title: 'Ingestion and quarantine',
    body: (
      <>
        <p>Every document takes the same path.</p>
        <ol>
          <li>
            <strong>Scan.</strong> Look-alike letters are mapped to Latin. Invisible and direction-control characters, hidden HTML and
            comments are removed. Sentences that read as instructions to an AI are removed. Pump language is flagged. An optional model
            classifier takes a second pass.
          </li>
          <li>
            <strong>Demote.</strong> A document that tried an injection drops to the lowest trust tier and is listed in the security log.
          </li>
          <li>
            <strong>Record.</strong> The cleaned text, and a hash of the original, enter the ledger.
          </li>
          <li>
            <strong>Extract.</strong> A model with no tools returns company, event and quote. A fact whose quote is not in the document is
            dropped.
          </li>
          <li>
            <strong>Trust.</strong> Fraud, default and regulatory action need an exchange or regulator filing, or two independent credible
            sources. Other facts from weak sources need corroboration. Held facts are shown with the reason and promoted if support arrives.
          </li>
        </ol>
      </>
    ),
  },
  {
    id: 'ledger',
    title: 'Evidence ledger and Merkle proofs',
    body: (
      <>
        <p>Each ledger entry commits to the one before it.</p>
        <Pre label="Ledger hashing">{`entry_hash = SHA256(prev_hash | doc_id | source | content_hash | raw_hash)
leaf       = SHA256("leaf:" + entry_hash)
node       = SHA256("node:" + left + right)`}</Pre>
        <p>
          Changing any stored text breaks the chain. A Merkle proof shows that one document was under a given root without revealing the
          others, and a separate Rust program, signal_verify, can audit an export. The ledger lives in memory and starts empty on restart.
          It is not signed.
        </p>
      </>
    ),
  },
  {
    id: 'citations',
    title: 'Citation verification',
    body: (
      <>
        <p>
          A claim survives only if its quote appears in the cited document after Unicode and whitespace normalisation. Small differences are
          tolerated (at least 92% similarity, never reordering), quotes under eight characters are refused, and every number in the claim
          must appear in the quote.
        </p>
        <p>This proves the source says it. It does not prove the source is right.</p>
      </>
    ),
  },
  {
    id: 'debate',
    title: 'Research desk and judge',
    body: (
      <>
        <p>
          Bull, bear and risk agents see accepted facts and price metrics, never raw text. They argue openings, then rebuttals and
          concessions. The judge is code: it re-verifies every citation, discards arguments that fail, and nudges the prior by a bounded
          amount.
        </p>
        <Pre label="Judge formula">{`adjustment  = clamp(0.08 * tanh(sum of argument weights), -0.10, +0.10)
probability = clamp(prior + adjustment, 0.05, 0.95)
range       = probability +/- 0.15 / sqrt(1 + number of cited claims)`}</Pre>
        <p>A stock is debated again only when its prior, metrics or facts change.</p>
      </>
    ),
  },
  {
    id: 'forecast',
    title: 'Forecasting and backtest results',
    body: (
      <>
        <p>The prior is a small tilt from three-month momentum against the index, scaled by volatility and bounded to 45&ndash;55%.</p>
        <p>
          <strong>There is no demonstrated predictive skill.</strong> A five-fold walk-forward test on 50 Nifty stocks (22,719 rows),
          predicting which stocks beat the median over 20 trading days, gave:
        </p>
        <Table
          head={['Model', 'Mean AUC', 'Folds beating a coin flip']}
          rows={[
            ['Logistic regression', '0.509', '3 of 5'],
            ['Gradient boosting', '0.508', '1 of 5'],
          ]}
        />
        <p>
          Neither model is switched on. Live forecasts are logged for scoring later. See the{' '}
          <a href="/api/forecast/scorecard">raw scorecard</a>.
        </p>
      </>
    ),
  },
  {
    id: 'risk',
    title: 'Risk and portfolio',
    body: (
      <>
        <p>
          Holdings are sized by edge per unit of volatility, then clipped: 10% per stock, 25% per sector, at least 10% cash. Five named
          stress scenarios run, and the portfolio is scaled down until the worst loses no more than 12%.
        </p>
        <p>
          A Monte Carlo run of 100,000 paths reports value-at-risk over four weeks. It assumes normal, independent shocks and so understates
          rare large losses.
        </p>
      </>
    ),
  },
  {
    id: 'watch',
    title: 'Price watch',
    body: (
      <p>
        A move is unusual when it is at least twice the stock&rsquo;s normal daily move and at least 1.5%. The desk then re-runs that stock
        and publishes an alert that cites verified evidence, or says that none exists. The same stock is not repeated within 30 minutes
        unless the move grows. Alerts never say buy or sell.
      </p>
    ),
  },
  {
    id: 'signing',
    title: 'Post-quantum signing',
    body: (
      <>
        <h3>Why</h3>
        <p>
          RSA and elliptic-curve signatures can be broken by a large quantum computer running Shor&rsquo;s algorithm. No such machine is
          known today. Signal uses a lattice-based scheme designed to resist it.
        </p>
        <h3>Algorithm</h3>
        <p>
          CRYSTALS-Dilithium at security level 3, standardised by NIST in FIPS 204 as ML-DSA-65. The C code is the authors&rsquo; reference
          implementation, copied unmodified at commit d35ba3f. One source builds both the server library and the browser WebAssembly. Tests
          check each against the other and against an independent implementation.
        </p>
        <Table
          head={['Object', 'Bytes']}
          rows={[
            ['Public key', '1,952'],
            ['Secret key', '4,032'],
            ['Signature', '3,309'],
          ]}
        />
        <h3>Your key</h3>
        <p>
          Created in your browser. The secret half is encrypted with AES-256-GCM under a key derived from your passphrase (PBKDF2-SHA256,
          600,000 iterations) and kept in this browser&rsquo;s local storage. It is decrypted only to sign. Neither it nor the passphrase is
          sent anywhere. There is no recovery.
        </p>
        <h3>The order</h3>
        <p>The signature covers the exact bytes sent. The review screen shows them before you consent.</p>
        <Pre label="Order format">{`{"v":1,"ticker":"TCS.NS","side":"buy","amount_inr":50000,
 "price_inr":<price you were shown>,"issued_at":<unix seconds>,
 "nonce":"<32 hex characters>","server_key_id":"<SHA-256 of server key>"}

context: "signal-bet-v1"`}</Pre>
        <h3>Server checks, in order</h3>
        <ol>
          <li>The signature verifies over the received bytes. Nothing is read before this.</li>
          <li>The order has exactly these fields and types, and was made for this server.</li>
          <li>It is less than five minutes old.</li>
          <li>The stock is covered and the price is within 1% of the server&rsquo;s.</li>
          <li>This key has not used this nonce.</li>
          <li>On a buy: 10% per stock, 25% per sector, 10% cash. On a sell: you hold enough.</li>
        </ol>
        <p>Limits apply to money invested at cost, against virtual capital of ₹10,00,000 per key.</p>
        <h3>The receipt</h3>
        <p>
          The server signs the bet number, your key id, a SHA-256 of your order, the time, its price and the price source, under context
          &ldquo;signal-receipt-v1&rdquo;. Your browser verifies it. The separate contexts mean a signature made for one purpose cannot be
          reused for the other.
        </p>
        <h3>Sealed forecasts</h3>
        <p>
          The server signs each new forecast with its probability, prices and time, under context &ldquo;signal-forecast-v1&rdquo;. A copy
          you keep shows later whether it was changed. The time is the server&rsquo;s own clock, and seals do not stop it from deleting or
          withholding forecasts.
        </p>
        <h3>What it does not prove</h3>
        <ul>
          <li>A signature proves possession of a key, not who the person is. Anyone can make a new key.</li>
          <li>The browser learns the server&rsquo;s public key from the server; it is not pinned.</li>
          <li>The code has not been independently audited and this is not a FIPS-validated module.</li>
          <li>The connection itself is ordinary TLS.</li>
          <li>Receipts show what the server accepted. They do not stop the server from deleting records.</li>
          <li>Bets are practice money. Nothing reaches an exchange.</li>
        </ul>
      </>
    ),
  },
  {
    id: 'api',
    title: 'API',
    body: (
      <>
        <Table
          head={['Endpoint', 'Purpose']}
          rows={[
            ['GET /api/health', 'Status, data source, model'],
            ['GET /api/universe', 'Covered stocks'],
            ['GET /api/prices/{ticker}', 'Daily closes beside the index'],
            ['POST /api/analyze', 'Run the desk'],
            ['POST /api/ingest', 'Add a document'],
            ['POST /api/news/refresh', 'Fetch news and regulator releases'],
            ['POST /api/shock/{kind}', 'Add a test scenario'],
            ['GET /api/forecast/scorecard', 'Backtest results'],
            ['GET /api/doc/{doc_id}', 'One stored document'],
            ['GET /api/ledger, /verify, /export, /proof/{id}', 'Inspect the ledger'],
            ['GET /api/alerts, /api/alerts/stream', 'Price alerts'],
            ['POST /api/watch/tick', 'Run one watch cycle'],
            ['GET /api/signing', 'Server public key and limits'],
            ['POST /api/bets', 'Submit a signed bet'],
            ['GET /api/seals/{ticker}', 'Signed forecasts'],
            ['POST /api/check-tip', 'Compare a tip with verified news; stores nothing'],
            ['GET /api/bets/{key_id}', 'Bets and receipts for a key'],
          ]}
        />
        <p>
          <a href="/api/docs">Interactive API explorer</a>. The API has no login. Bet history can be read by anyone who knows the key id.
        </p>
      </>
    ),
  },
  {
    id: 'operations',
    title: 'Reliability, security and deployment',
    body: (
      <>
        <ul>
          <li>Model calls are rate limited, retried and given fallback models. Failing dependencies are paused by a circuit breaker.</li>
          <li>If live prices fail, the desk can switch to synthetic data, and the screen says so.</li>
          <li>Request sizes are capped and costly requests are rate limited per client.</li>
          <li>A Content Security Policy allows only the site&rsquo;s own scripts and WebAssembly.</li>
          <li>Deployed as one container running as a non-root user.</li>
          <li>
            The server signing key comes from the SIGNAL_SIGNING_KEY secret. Bets are in a local SQLite file, which a free host may erase on
            redeploy.
          </li>
        </ul>
      </>
    ),
  },
  {
    id: 'limitations',
    title: 'Limitations',
    body: (
      <ul>
        <li>Forecasts have no demonstrated skill and are not advice.</li>
        <li>Only headlines and short summaries are read, not full filings.</li>
        <li>Scanner and trust rules are heuristics, and a new attack may pass them.</li>
        <li>Rate sensitivity is simplified.</li>
        <li>Prices are delayed.</li>
        <li>The signing limits listed above.</li>
      </ul>
    ),
  },
  {
    id: 'references',
    title: 'References',
    body: (
      <ul>
        <li>
          <a href="https://csrc.nist.gov/pubs/fips/204/final">NIST FIPS 204, Module-Lattice-Based Digital Signature Standard</a>
        </li>
        <li>
          <a href="https://github.com/pq-crystals/dilithium">pq-crystals/dilithium reference implementation</a>
        </li>
        <li>
          <a href="https://pq-crystals.org/dilithium/">CRYSTALS-Dilithium project page</a>
        </li>
        <li>
          <a href={REPO}>Signal source code</a>
        </li>
      </ul>
    ),
  },
]

type Go = (path: string) => (e?: MouseEvent) => void

export default function Docs({ go }: { go: Go }) {
  useEffect(() => {
    document.getElementById(window.location.hash.slice(1))?.scrollIntoView()
  }, [])

  return (
    <div className="paper">
      <nav className="appbar" aria-label="Site">
        <a href="/" onClick={go('/')} className="brand-link">
          <Roundel size={28} />
          <b>SIGNAL</b>
        </a>
        <a href="/app" onClick={go('/app')}>
          Open the desk
        </a>
      </nav>
      <div className="paper-body">
        <nav className="paper-toc" aria-label="Contents">
          <ol>
            {SECTIONS.map((s) => (
              <li key={s.id}>
                <a href={`#${s.id}`}>{s.title}</a>
              </li>
            ))}
          </ol>
        </nav>
        <main id="main" tabIndex={-1}>
          <h1>How Signal works</h1>
          <p className="muted">Technical paper, written from the code as of December 2026.</p>
          {SECTIONS.map((s, i) => (
            <section key={s.id} id={s.id} aria-labelledby={`${s.id}-h`}>
              <h2 id={`${s.id}-h`}>
                {i + 1}. {s.title}
              </h2>
              {s.body}
            </section>
          ))}
        </main>
      </div>
    </div>
  )
}
