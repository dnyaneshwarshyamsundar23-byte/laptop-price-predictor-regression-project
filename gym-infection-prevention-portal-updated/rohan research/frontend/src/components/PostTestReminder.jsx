export default function PostTestReminder({ onStart }) {
  return (
    <section className="posttest-alert">
      <div className="notification-icon">🔔</div>
      <div>
        <span className="card-kicker">FOLLOW-UP ASSESSMENT</span>
        <h2>Your Post-Test Is Now Available</h2>
        <p>
          You completed all intervention modules. Your post-test is ready.
        </p>
        <button className="primary-button" onClick={onStart}>
          START POST-TEST
        </button>
      </div>
    </section>
  );
}
