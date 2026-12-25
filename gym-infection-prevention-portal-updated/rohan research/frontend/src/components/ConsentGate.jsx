import { useEffect, useRef, useState } from "react";

function currentDateLabel() {
  return new Intl.DateTimeFormat(undefined, {
    year: "numeric",
    month: "long",
    day: "numeric",
  }).format(new Date());
}

export default function ConsentGate({ onContinue }) {
  const canvasRef = useRef(null);
  const drawingRef = useRef(false);
  const lastPointRef = useRef(null);
  const signatureLengthRef = useRef(0);
  const signatureRef = useRef("");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [agreed, setAgreed] = useState(false);
  const [signatureData, setSignatureData] = useState("");
  const [signatureError, setSignatureError] = useState("");

  useEffect(() => {
    const canvas = canvasRef.current;
    const context = canvas.getContext("2d");

    function resizeCanvas() {
      const bounds = canvas.getBoundingClientRect();
      const ratio = window.devicePixelRatio || 1;
      const savedSignature = signatureRef.current;
      canvas.width = Math.round(bounds.width * ratio);
      canvas.height = Math.round(bounds.height * ratio);
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
      context.strokeStyle = "#18382d";
      context.fillStyle = "#18382d";
      context.lineWidth = 2.4;
      context.lineCap = "round";
      context.lineJoin = "round";

      if (savedSignature) {
        const image = new Image();
        image.onload = () => context.drawImage(
          image,
          0,
          0,
          bounds.width,
          bounds.height,
        );
        image.src = savedSignature;
      }
    }

    resizeCanvas();
    window.addEventListener("resize", resizeCanvas);
    return () => window.removeEventListener("resize", resizeCanvas);
  }, []);

  function getCanvasPoint(event) {
    const bounds = canvasRef.current.getBoundingClientRect();
    return {
      x: event.clientX - bounds.left,
      y: event.clientY - bounds.top,
    };
  }

  function startSignature(event) {
    event.preventDefault();
    const canvas = canvasRef.current;
    canvas.setPointerCapture(event.pointerId);
    drawingRef.current = true;
    const point = getCanvasPoint(event);
    const context = canvas.getContext("2d");
    context.beginPath();
    context.moveTo(point.x, point.y);
    context.lineTo(point.x + 0.1, point.y + 0.1);
    context.stroke();
    lastPointRef.current = point;
  }

  function drawSignature(event) {
    if (!drawingRef.current) return;
    event.preventDefault();
    const point = getCanvasPoint(event);
    const context = canvasRef.current.getContext("2d");
    signatureLengthRef.current += Math.hypot(
      point.x - lastPointRef.current.x,
      point.y - lastPointRef.current.y,
    );
    context.beginPath();
    context.moveTo(lastPointRef.current.x, lastPointRef.current.y);
    context.lineTo(point.x, point.y);
    context.stroke();
    lastPointRef.current = point;
  }

  function finishSignature() {
    if (!drawingRef.current) return;
    drawingRef.current = false;
    lastPointRef.current = null;
    if (signatureLengthRef.current < 10) {
      setSignatureError("Draw a complete signature, not just a dot.");
      return;
    }
    const signature = canvasRef.current.toDataURL("image/png");
    signatureRef.current = signature;
    setSignatureData(signature);
    setSignatureError("");
  }

  function clearSignature() {
    drawingRef.current = false;
    lastPointRef.current = null;
    signatureLengthRef.current = 0;
    const canvas = canvasRef.current;
    const bounds = canvas.getBoundingClientRect();
    canvas.getContext("2d").clearRect(0, 0, bounds.width, bounds.height);
    signatureRef.current = "";
    setSignatureData("");
  }

  function submitConsent(event) {
    event.preventDefault();
    if (!agreed) {
      setSignatureError("Check “I agree and continue” before proceeding.");
      return;
    }
    if (!signatureData) {
      setSignatureError("Draw your signature before continuing.");
      return;
    }

    onContinue({
      name: name.trim(),
      email: email.trim().toLowerCase(),
      consent_accepted: agreed,
      signature_data: signatureData,
    });
  }

  return (
    <main className="consent-page">
      <header className="consent-header">
        <span className="research-badge">GYM INFECTION PREVENTION RESEARCH</span>
        <h1>Participant Information & Consent</h1>
        <p>Review this summary, then sign and agree before continuing to login or registration.</p>
      </header>

      <section className="consent-card" aria-label="Study information">
        <div className="consent-study-title">
          <strong>Study</strong>
          <p>
            A study evaluating a QR code-based educational intervention on
            knowledge and practices for preventing cross-infection among novice
            gym users in selected colleges of Pune City, Maharashtra, India.
          </p>
        </div>

        <div className="consent-sections">
          <section>
            <h2>Purpose and activities</h2>
            <p>
              The study compares pre-test and post-test knowledge and practices.
              If you participate, you will complete a questionnaire, use QR code
              learning modules with short videos, infographics and guidelines,
              then complete the same assessment tools again.
            </p>
          </section>
          <section>
            <h2>Who may participate</h2>
            <p>
              You must be 18–25, a novice gym user enrolled within the last
              three months, willing and available during data collection, able
              to understand English or Marathi, and have a smartphone with QR
              scanning and internet access. Those with more than three months
              of gym use or prior formal gym infection-prevention training are
              not eligible.
            </p>
          </section>
          <section>
            <h2>Risks and benefits</h2>
            <p>
              No physical risks are expected. Questionnaires or learning
              materials may cause minor inconvenience or fatigue, and no
              research-related physical injury is expected. You may gain
              awareness of safer gym practices, but there may be no direct
              medical benefit.
            </p>
          </section>
          <section>
            <h2>Privacy, choice and costs</h2>
            <p>
              Your information is confidential and used for this research.
              Authorized research-team members and the ethics committee may
              review records; your identity will not appear in reports or
              publications. Participation is voluntary. You may refuse or
              withdraw at any time without giving a reason, penalty or effect
              on your education, rights or services. No payment is planned and
              no additional cost is expected; you use your own phone and
              internet.
            </p>
          </section>
        </div>

        <section className="consent-contact">
          <h2>Questions or concerns</h2>
          <p>
            <strong>Mr. Rohan More</strong>, M.Sc. Nursing Student, Medical-Surgical
            Nursing, Symbiosis College of Nursing, Symbiosis International
            (Deemed University), Pune, Maharashtra
          </p>
          <p>
            Telephone: <a href="tel:7620717518">7620717518</a>
            <span aria-hidden="true"> · </span>
            Email: <a href="mailto:rohanmore9646@gmail.com">rohanmore9646@gmail.com</a>
          </p>
          <p>
            Research guide: <strong>Dr. Lija Prince</strong>, Associate Professor,
            Obstetric and Gynecological Nursing, Symbiosis College of Nursing,
            Symbiosis International (Deemed University), Pune.
          </p>
        </section>

        <p className="consent-declaration">
          By signing, you confirm that you have read and understood this
          information, had the opportunity to ask questions, understand that
          participation is voluntary and may be withdrawn, and freely agree to
          take part.
        </p>

        <form className="consent-form" onSubmit={submitConsent}>
          <div className="consent-identity-fields">
            <label>
              Participant name
              <input
                autoComplete="name"
                required
                minLength={2}
                maxLength={150}
                value={name}
                onChange={(event) => setName(event.target.value)}
              />
            </label>
            <label>
              Email address
              <input
                autoComplete="email"
                type="email"
                required
                maxLength={255}
                value={email}
                onChange={(event) => setEmail(event.target.value)}
              />
            </label>
            <div className="consent-date">
              <span>Consent date</span>
              <strong>{currentDateLabel()}</strong>
            </div>
          </div>

          <label className="consent-signature-label" htmlFor="participant-signature">
            Digital signature
            <span>Draw with your finger or mouse in the box.</span>
          </label>
          <canvas
            ref={canvasRef}
            id="participant-signature"
            className="signature-canvas"
            aria-label="Draw your digital signature"
            onPointerDown={startSignature}
            onPointerMove={drawSignature}
            onPointerUp={finishSignature}
            onPointerCancel={finishSignature}
          />
          <button
            className="signature-clear-button"
            type="button"
            onClick={clearSignature}
          >
            Clear signature
          </button>
          {signatureError && <p className="error">{signatureError}</p>}

          <label className="consent-agreement">
            <input
              type="checkbox"
              checked={agreed}
              onChange={(event) => setAgreed(event.target.checked)}
            />
            <span>I agree and continue</span>
          </label>
          <button
            className="primary-button full"
            type="submit"
            disabled={!agreed || !signatureData || !name.trim() || !email.trim()}
          >
            CONTINUE
          </button>
          <p className="consent-date-note">
            Your acceptance date and signature are saved securely with your participant record.
          </p>
        </form>
      </section>
      <footer>
        <strong>Gym Infection Prevention Research Portal</strong>
        <br />
        Symbiosis College of Nursing, Symbiosis International (Deemed University), Pune
      </footer>
    </main>
  );
}
