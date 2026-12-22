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
            <img src="/eye.svg" alt="" width="32" height="32" />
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
