import { Button } from "@base-ui/react/button";
import { Toggle } from "@base-ui/react/toggle";
import { useEffect, useRef, useState } from "react";
import { useMatchup } from "./api";
import { BuyPlan, CommunityBuilds } from "./Recommendations";
import { Art } from "./art";
import { sideNames, type Draft, type Hero, type Prediction } from "./model";

const percent = (value: number) => (100 * value).toFixed(1) + "%";
function Points({ change }: { change: number }) {
  // Subtracting the displayed factors from the prediction can leave roundoff.
  if (Math.abs(change) < 1e-12) return <strong>0.0 pp</strong>;
  const magnitude = Math.abs(100 * change);
  return (
    <strong className={change > 0 ? "up" : "down"}>
      {change > 0 ? "+" : "−"}
      {magnitude < 0.05 ? "<0.1" : magnitude.toFixed(1)} pp
    </strong>
  );
}

function Forecast({
  prediction,
  heading,
}: {
  prediction: Prediction;
  heading: React.Ref<HTMLHeadingElement>;
}) {
  const { win_probability, base_probability, factors, other, warnings, side } =
    prediction;
  const chance = Number((100 * win_probability).toFixed(1));
  const outlook = chance < 49 ? "Behind" : chance > 51 ? "Ahead" : "About even";
  return (
    <section className="panel forecast" data-outlook={outlook}>
      <h2 ref={heading} tabIndex={-1}>
        Win probability
      </h2>
      <div className="estimate">
        <strong>{percent(win_probability)}</strong>
        <span>
          <b>{outlook}</b>
          <br />
          {side === null ? "Both sides averaged" : sideNames[side]}
        </span>
      </div>
      <div className="odds" aria-hidden>
        <div style={{ width: 100 * win_probability + "%" }} />
      </div>
      {warnings.map((w) => (
        <p className="warning" key={w.hero_id}>
          The model hasn’t learned how picking {w.hero_name} affects your odds.
          This estimate leaves out that pick’s individual effect.
        </p>
      ))}
      <div className="row factorHeading">
        <h2>Top factors</h2>
        <p>Base {percent(base_probability)}</p>
      </div>
      {factors.length === 0 && (
        <p>No single factor stands out for this draft.</p>
      )}
      {factors.map((f) => (
        <div className="factor" key={f.key}>
          <div className="row">
            <b className={f.favors === "your team" ? "up" : "down"}>
              Favors {f.favors}
            </b>
            <Points change={f.contribution} />
          </div>
          <p>{f.text}</p>
        </div>
      ))}
      <div className="row factor">
        <b>Other factors</b>
        <Points change={other} />
      </div>
      <p className="units">Changes are in percentage points (pp).</p>
    </section>
  );
}

export function PlayerHeading({
  player,
  onEdit,
}: {
  player: Hero;
  onEdit: () => void;
}) {
  const title = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    title.current?.focus();
  }, []);
  return (
    <div className="row heading">
      <div className="row player">
        <Art asset={player} portrait />
        <div>
          <small>Instant Matchup</small>
          <h1 tabIndex={-1} ref={title}>
            {player.name}
          </h1>
        </div>
      </div>
      <Button onClick={onEdit}>← Edit roster</Button>
    </div>
  );
}

export function Results({
  draft,
  heroes,
  onEdit,
}: {
  draft: Draft;
  heroes: Hero[];
  onEdit: () => void;
}) {
  const { data, error, retry, heading } = useMatchup(draft);
  const [plan, setPlan] = useState(false);
  const [builds, setBuilds] = useState(false);
  const byId = new Map(heroes.map((h) => [h.id, h]));
  const player = byId.get(draft.hero_id)!;
  const sides = draft.side
    ? [
        `${sideNames[draft.side]} · Your team`,
        sideNames[draft.side === "Team0" ? "Team1" : "Team0"],
      ]
    : ["Your team", "Enemy team"];
  return (
    <main className="setup results">
      <PlayerHeading player={player} onEdit={onEdit} />
      <div className="draftSummary">
        {[draft.your_team, draft.enemy_team].map((team, index) => (
          <section key={index} className={index ? "enemy" : "friendly"}>
            <h2 className="team">{sides[index]}</h2>
            <div className="cards">
              {team.map((id) => {
                const hero = byId.get(id);
                return (
                  hero && (
                    <div key={id}>
                      <Art asset={hero} portrait />
                      <span>{hero.name}</span>
                    </div>
                  )
                );
              })}
            </div>
          </section>
        ))}
      </div>
      <div role="status" className={data ? "srOnly" : "panel notice"}>
        {data
          ? `Your team has a ${percent(data.win_probability)} win probability. Six threats ranked for ${player.name}.`
          : (error ?? "Calculating matchup…")}
        {error && <Button onClick={retry}>Retry matchup</Button>}
      </div>
      {data && (
        <div className="predictions">
          <Forecast heading={heading} prediction={data} />
          <section className="panel ranking">
            <h2>Who Counters You</h2>
            {!data.threats.some((threat) => threat.counters_you) && (
              <p className="noCounters">No strong counters in this draft.</p>
            )}
            <ol>
              {data.threats.map((threat, i) => {
                const hero = byId.get(threat.hero_id);
                return (
                  <li key={threat.hero_id}>
                    <span aria-hidden>{i + 1}</span>
                    {hero && <Art asset={hero} portrait />}
                    <div>
                      <div className="row">
                        <b>{hero?.name ?? `Hero ${threat.hero_id}`}</b>
                        {threat.counters_you && (
                          <span className="tag">Counters you</span>
                        )}
                      </div>
                      <p>{threat.reason}</p>
                    </div>
                  </li>
                );
              })}
            </ol>
          </section>
        </div>
      )}
      <div className="actions">
        <Toggle pressed={plan} onPressedChange={setPlan}>
          Recommended items
        </Toggle>
        <Toggle pressed={builds} onPressedChange={setBuilds}>
          Community builds
        </Toggle>
      </div>
      {(plan || builds) && (
        <div className="suggestions">
          {plan && <BuyPlan draft={draft} heroes={heroes} />}
          {builds && (
            <CommunityBuilds
              heroes={heroes}
              heroId={player.id}
              enemies={draft.enemy_team}
            />
          )}
        </div>
      )}
    </main>
  );
}
