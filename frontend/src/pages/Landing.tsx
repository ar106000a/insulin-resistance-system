// Public landing page: what IR Detect is, how it works, and how far to trust it.
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import api from '../api/client'
import GlucoseDemo from '../components/GlucoseDemo'
import Logo from '../components/Logo'
import ThemeToggle from '../components/ThemeToggle'
import TrendChart from '../components/TrendChart'
import { Readings } from '../components/RiskVisuals'
import type { ChartPoint, ModelInfo } from '../types'

const SAMPLE_TREND: ChartPoint[] = [
  { date: 'Jan', iso_date: '', score: 58, level: 'Medium', bmi: 29, glucose: 118 },
  { date: 'Feb', iso_date: '', score: 54, level: 'Medium', bmi: 28.6, glucose: 114 },
  { date: 'Mar', iso_date: '', score: 47, level: 'Medium', bmi: 28.1, glucose: 109 },
  { date: 'Apr', iso_date: '', score: 39, level: 'Medium', bmi: 27.4, glucose: 104 },
  { date: 'May', iso_date: '', score: 31, level: 'Low', bmi: 26.9, glucose: 98 },
  { date: 'Jun', iso_date: '', score: 26, level: 'Low', bmi: 26.2, glucose: 95 },
]

const FAQ = [
  ['What is insulin resistance?',
    'Your cells stop responding well to insulin, so your body has to make more of it to keep blood sugar normal. It usually has no symptoms for years and often comes before type 2 diabetes. Caught early, it can often be reversed with changes to diet, activity and sleep.'],
  ['What do I need to do a check?',
    'Your age, weight, height, whether a parent or sibling has diabetes, and a fasting blood glucose reading. The reading can come from a lab report or a home glucometer, taken before eating in the morning.'],
  ['Is this a diagnosis?',
    'No. IR Detect estimates risk from a few measurements. A Medium or High result is a reason to see a doctor and ask for a fasting insulin or HbA1c test, which can confirm it.'],
  ['Who can see my data?',
    'Only you. Your name and phone number are stored encrypted, administrators see totals but never individual records, and you can download or delete everything from your account at any time.'],
]

export default function Landing() {
  const [scrolled, setScrolled] = useState(false)
  const [model, setModel] = useState<ModelInfo | null>(null)

  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 8)
    on()
    window.addEventListener('scroll', on, { passive: true })
    return () => window.removeEventListener('scroll', on)
  }, [])

  useEffect(() => {
    api.get<ModelInfo>('/model-info').then((r) => setModel(r.data)).catch(() => undefined)
  }, [])

  const pct = (v?: number) => (v == null ? '…' : `${Math.round(v * 100)}%`)
  const glucoseWeight = model?.feature_importances?.glucose

  return (
    <>
      <header className={`landing-nav ${scrolled ? 'scrolled' : ''}`}>
        <div className="frame">
          <Logo />
          <nav className="links" aria-label="Page sections">
            <a href="#how">How it works</a>
            <a href="#features">What you get</a>
            <a href="#science">The science</a>
            <a href="#faq">Questions</a>
          </nav>
          <div className="row">
            <ThemeToggle />
            <Link to="/login" className="btn btn-quiet btn-sm hide-sm">Log in</Link>
            <Link to="/register" className="btn btn-sm">Get started</Link>
          </div>
        </div>
      </header>

      <section className="hero">
        <div className="frame">
          <div>
            <h1>Catch insulin resistance years before diabetes.</h1>
            <p className="lede">
              Four everyday measurements tell you whether your blood sugar is heading the wrong way.
              IR Detect shows where you stand, tracks it month by month, and tells you what to change first.
            </p>
            <div className="cta">
              <Link to="/register" className="btn btn-lg">Check my risk</Link>
              <Link to="/login" className="btn btn-quiet btn-lg">I have an account</Link>
            </div>
            <p className="fine">Free. About a minute. A risk estimate, not a diagnosis.</p>
          </div>
          <GlucoseDemo />
        </div>
      </section>

      <section className="section" id="how">
        <div className="frame">
          <div className="section-intro">
            <h2>From four numbers to a plan</h2>
            <p>No lab visit needed if you already have a recent fasting glucose reading.</p>
          </div>
          <ol className="steps">
            <li>
              <h3>Enter your numbers</h3>
              <p>Age, weight, height, a fasting glucose reading and whether diabetes runs in your family.</p>
            </li>
            <li>
              <h3>See where you stand</h3>
              <p>A Low, Medium or High risk, each reading placed on its medical range, and the reasons behind the result.</p>
            </li>
            <li>
              <h3>Act and re-check</h3>
              <p>Follow the steps in priority order and check again every four weeks to see whether your risk is falling.</p>
            </li>
          </ol>
        </div>
      </section>

      <section className="section" id="features">
        <div className="frame">
          <div className="section-intro">
            <h2>Built to be read at a glance</h2>
            <p>Every screen answers one question: am I getting better or worse, and what do I do about it?</p>
          </div>
          <div className="features">
            <article className="feature wide">
              <div>
                <h3>Every number on its range</h3>
                <p>Readings are shown the way a lab report does it: next to the cut-offs doctors use, so a
                  glucose of 112 means something the moment you see it.</p>
              </div>
              <div className="visual"><Readings glucose={112} bmi={27.4} /></div>
            </article>
            <article className="feature">
              <h3>Alerts when your risk climbs</h3>
              <p>If a new check puts you in a higher band than your recent ones, you're told straight away.
                One-off blips are filtered out.</p>
              <div className="visual">
                <div className="mini-alert">
                  <div><strong>Your risk went from Medium to High.</strong>
                    <span>Book a fasting insulin or HbA1c test with your doctor.</span></div>
                </div>
              </div>
            </article>
            <article className="feature">
              <h3>Next steps in priority order</h3>
              <p>Advice is ranked for your result and your habits, so the first thing on the list is the one
                that matters most.</p>
              <div className="visual">
                <ol className="mini-steps">
                  <li><span>1</span>Cut sugary drinks and refined carbs</li>
                  <li><span>2</span>Walk 30 minutes, five days a week</li>
                  <li><span>3</span>Sleep seven to nine hours</li>
                </ol>
              </div>
            </article>
            <article className="feature wide">
              <div>
                <h3>Your trend, month by month</h3>
                <p>Each check is saved, so you can see whether the changes you've made are working, and
                  download any result as a PDF to show your doctor.</p>
              </div>
              <div className="visual"><TrendChart data={SAMPLE_TREND} /></div>
            </article>
          </div>
        </div>
      </section>

      <section className="section" id="science">
        <div className="frame science">
          <div className="section-intro">
            <h2>Honest about what it can tell you</h2>
            <p>
              The risk model is a {model?.algorithm ?? 'gradient boosting'} classifier trained on the Pima
              Indians Diabetes Dataset from the US National Institute of Diabetes. It agrees with a
              HOMA-IR based label about {pct(model?.accuracy)} of the time on data it never saw in training.
            </p>
            <p>
              That's useful for spotting who should get tested, and not good enough to replace the test.
              If the model is ever unavailable, a transparent rule set based on clinical cut-offs answers instead.
            </p>
          </div>
          <dl>
            <div><dt>Accuracy on unseen data</dt><dd>{pct(model?.accuracy)}</dd></div>
            <div><dt>Balanced score (macro-F1)</dt><dd>{pct(model?.macro_f1)}</dd></div>
            <div><dt>Records trained on</dt><dd>{model?.usable_records ?? 768}</dd></div>
            <div><dt>Weight given to glucose</dt><dd>{pct(glucoseWeight)}</dd></div>
          </dl>
        </div>
      </section>

      <section className="section" id="faq">
        <div className="frame">
          <div className="section-intro"><h2>Questions</h2></div>
          <div className="faq">
            {FAQ.map(([q, a]) => (
              <details key={q}><summary>{q}</summary><p>{a}</p></details>
            ))}
          </div>
        </div>
      </section>

      <section className="closing">
        <div className="frame">
          <h2>Find out where your blood sugar is heading.</h2>
          <Link to="/register" className="btn btn-lg">Check my risk</Link>
        </div>
      </section>

      <footer className="site-footer">
        <div className="frame">
          <span>IR Detect. A final-year project at the Islamia University of Bahawalpur.</span>
          <span>Risk estimate only. Always confirm with a doctor.</span>
        </div>
      </footer>
    </>
  )
}
