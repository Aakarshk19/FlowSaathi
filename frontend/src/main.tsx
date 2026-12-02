import { StrictMode, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

const days = Array.from({ length: 31 }, (_, index) => index + 1);

function App() {
  const [view, setView] = useState("Home");
  const [checkedIn, setCheckedIn] = useState(false);
  return <main className="app-shell">
    <aside><a className="brand" href="#home">✦ FlowSaathi</a><p>YOUR SPACE</p>{["Home", "Calendar", "Journal", "Chat", "Insights", "Settings"].map(item => <button className={view === item ? "nav active" : "nav"} onClick={() => setView(item)} key={item}>{item}</button>)}<div className="care-note">Your information stays private and is never used to train public AI models.</div></aside>
    <section className="content" id="home"><header><div><p className="eyebrow">TUESDAY, 11 AUGUST</p><h1>Hello, there.</h1></div><button className="avatar" aria-label="Open profile">A</button></header>
      {view === "Home" && <><section className="hero-card"><div><p className="eyebrow">CYCLE OVERVIEW</p><h2>Your next period is estimated in <strong>6–9 days.</strong></h2><p>Based on your recent entries. Log more cycles to improve this estimate.</p><button onClick={() => setView("Calendar")}>View calendar</button></div><div className="orb">72%<small>confidence</small></div></section>
      <section className="grid"><article><p className="eyebrow">DAILY CHECK-IN</p><h3>How are you feeling today?</h3><div className="moods">{["🙂", "😌", "😟", "😣", "😴"].map(face => <button aria-label="Select mood" key={face}>{face}</button>)}</div><button className="text-button" onClick={() => setCheckedIn(true)}>{checkedIn ? "Check-in saved" : "Save check-in"}</button></article><article><p className="eyebrow">A GENTLE INSIGHT</p><h3>Patterns are built slowly.</h3><p>Log your mood and symptoms over a few cycles to reveal trends that feel useful to you.</p><button className="text-button" onClick={() => setView("Journal")}>Open journal →</button></article></section></>}
      {view === "Calendar" && <section className="panel"><p className="eyebrow">AUGUST 2026</p><h2>Cycle calendar</h2><div className="week">{["M","T","W","T","F","S","S"].map((day,i)=><span key={`${day}${i}`}>{day}</span>)}</div><div className="calendar">{days.map(day=><button className={day >= 17 && day <= 21 ? "period" : day === 28 ? "ovulation" : ""} key={day}>{day}</button>)}</div><p className="legend"><i className="pink"/> Predicted period <i className="purple"/> Estimated ovulation</p></section>}
      {view !== "Home" && view !== "Calendar" && <section className="panel"><p className="eyebrow">{view.toUpperCase()}</p><h2>{view} is ready for your information.</h2><p>This screen connects to the secure FlowSaathi API once you sign in.</p></section>}</section></main>;
}
createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
