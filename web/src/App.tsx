import { Activity, useState } from "react";
import { Button } from "@base-ui/react/button";
import { Tooltip } from "@base-ui/react/tooltip";
import { Setup } from "./Setup";
import { Builds, Probability, Purchases, Scoreboard, Threats } from "./Panels";
import { initialRoster, mockMatch } from "./mock/match";
import { Art } from "./art";
import type { Hero } from "./model";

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
  const [selected, setSelected] = useState<Hero | null>(null);
  const hero = demo ? initialRoster[0] : selected;
  return (
    <Tooltip.Provider>
      <header>
        <div className="mast">
          <div className="brand">
            <svg
              aria-hidden="true"
              viewBox="0 0 64 50"
              width="38"
              height="32"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.2"
              strokeLinejoin="round"
            >
              <path
                id="wing"
                d="M32 43 25 37Q14 38 2 21L17 25Q9 19 6 5L26 18 32 2M25 37 29 32 16 25M26 18 29 24 15 15"
              />
              <use href="#wing" transform="translate(64 0) scale(-1 1)" />
              <circle cx="32" cy="28" r="6" />
              <path d="M32 12v9M32 35v7M27 41l5 6 5-6" />
            </svg>
            SoulLedger
          </div>
          <Button disabled className="steam">
            Sign in with Steam
          </Button>
          <div className="activeHero">
            {hero && <Art asset={hero} portrait />}
            <div>
              <small>Active hero</small>
              <b>{hero?.name ?? "None selected"}</b>
            </div>
          </div>
          <Button className="demo" onClick={() => setDemo(!demo)}>
            {demo ? "← Instant Matchup" : "Broadcast demo"}
          </Button>
        </div>
      </header>
      <Activity mode={demo ? "hidden" : "visible"}>
        <Setup onHeroChange={setSelected} />
      </Activity>
      {demo && <Demo />}
    </Tooltip.Provider>
  );
}
