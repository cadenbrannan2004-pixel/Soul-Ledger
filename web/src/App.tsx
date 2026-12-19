import { Activity, useState } from "react";
import { Button } from "@base-ui/react/button";
import { Tooltip } from "@base-ui/react/tooltip";
import { Setup } from "./Setup";
import { Builds, Probability, Purchases, Scoreboard, Threats } from "./Panels";
import { mockMatch } from "./mock/match";

function Demo() {
  const match = mockMatch();
  const { seconds } = match;
  return (
    <main>
      <div className="row heading">
        <div>
          <small>Broadcast demo · Simulated data</small>
          <h1>Match overview</h1>
        </div>
        <div className="clock">
          {Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, "0")}{" "}
          <span>~{match.delay} s behind</span>
        </div>
      </div>
      <div className="dashboard">
        <Scoreboard {...match} />
        <aside>
          <Probability {...match.forecast} />
          <Threats threats={match.threats} />
        </aside>
        <Purchases purchases={match.purchases} />
        <Builds builds={match.builds} />
      </div>
    </main>
  );
}
export default function App() {
  const [demo, setDemo] = useState(false);
  return (
    <Tooltip.Provider>
      <header>
        <div className="row mast">
          <div className="brand">
            <svg
              aria-hidden="true"
              width="42"
              height="42"
              viewBox="0 0 48 48"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <path d="M24 2 43 24 24 46 5 24Z M1 24Q24 -1 47 24Q24 49 1 24Z" />
              <circle cx="24" cy="24" r="9" />
              <path fill="currentColor" d="M24 17 27 24 24 31 21 24Z" />
            </svg>
            SoulLedger
          </div>
          <Button className="demo" onClick={() => setDemo(!demo)}>
            {demo ? "← Instant Matchup" : "Broadcast demo"}
          </Button>
        </div>
      </header>
      <Activity mode={demo ? "hidden" : "visible"}>
        <Setup />
      </Activity>
      {demo && <Demo />}
    </Tooltip.Provider>
  );
}
