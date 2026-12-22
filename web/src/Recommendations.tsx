import { Button } from "@base-ui/react/button";
import { Collapsible } from "@base-ui/react/collapsible";
import { Toggle } from "@base-ui/react/toggle";
import { useState } from "react";
import { useBuilds, useBuyPlan } from "./api";
import { BuildId } from "./BuildId";
import { Art, cost } from "./art";
import type { Draft, Hero } from "./model";
import type { components } from "./schema";

type Schema = components["schemas"];
const labels: Record<string, string> = {
  Control: "Crowd control",
  Gun: "Bullet damage",
  Spirit: "Spirit damage",
  Melee: "Melee damage",
  Mobile: "Mobility",
  Tank: "High health",
};
const needLabel = (need: string) => labels[need] ?? need;
const activation = {
  active: "Activate",
  passive: "Triggered",
  innate: "Always on",
};

function Feedback({
  panel,
  data,
  warnings = data?.warnings ?? [],
  error,
  retry,
  loading,
}: {
  panel: string;
  warnings?: string[];
  data?: Schema["BuyPlan"] | Schema["BuildRanking"];
  error?: string;
  retry: () => void;
  loading: string;
}) {
  const fitReady = panel === "enemy fit" && data?.status === "ready";
  const retryable = error || data?.status === "unavailable";
  return (
    <>
      <p role="status" className={fitReady ? "srOnly" : undefined}>
        {data
          ? fitReady
            ? "Enemy fit loaded."
            : data.summary
          : (error ?? loading)}
      </p>
      {warnings.map((warning, i) => (
        <p key={i} className="warning">
          {warning}
        </p>
      ))}
      {retryable && <Button onClick={retry}>Retry {panel}</Button>}
    </>
  );
}

function Purchase({ entry }: { entry: Schema["Purchase"] }) {
  const {
    item,
    timing,
    needs,
    effects,
    tag,
    mode,
    components,
    buy_separately,
  } = entry;
  const modes = new Set([mode, ...effects.map((e) => e.mode)]);
  return (
    <article>
      <div className="detail">
        <Art asset={item} />
        <div>
          <small>
            {timing} · {needs.map(needLabel).join(" + ")}
          </small>
          <h3>{item.name}</h3>
          <p>
            Tier {item.tier} · {item.slot} · {cost(item)} souls
          </p>
        </div>
      </div>
      <p className="advice">{entry.reason}</p>
      {Array.from(modes, (m) => {
        const tags = new Set(
          effects.filter((e) => e.mode === m).map((e) => e.tag),
        );
        if (m === mode && tag) tags.add(tag);
        return (
          <p key={m}>
            <b>{activation[m]}</b> {Array.from(tags).join(" · ")}
          </p>
        );
      })}
      {buy_separately ? (
        <p>Buy separately at full price. Another upgrade uses the component.</p>
      ) : (
        components.length > 0 && (
          <p>Builds from {components.map((c) => c.name).join(" + ")}</p>
        )
      )}
    </article>
  );
}

export function BuyPlan({ draft, heroes }: { draft: Draft; heroes: Hero[] }) {
  const request = useBuyPlan(draft);
  const skipped = request.data?.skipped ?? [];
  function explain(s: Schema["SkippedNeed"]) {
    const names = s.enemy_ids
      .map((id) => heroes.find((h) => h.id === id)?.name ?? `Hero ${id}`)
      .join(", ");
    const why =
      s.reason === "plan_full"
        ? "Other purchases take priority."
        : s.reason === "no_supported_item"
          ? "No reliable counter item found."
          : s.enemy_ids.length > 1
            ? "These enemies don’t pose enough of a threat to justify a special purchase."
            : "This threat alone doesn’t call for a special purchase.";
    return (
      <p key={s.need}>
        <b>
          {needLabel(s.need)} from {names}
        </b>{" "}
        · {why}
      </p>
    );
  }
  const skippedBuys = skipped.filter((s) => s.reason !== "below_threshold");
  const minor = skipped.filter((s) => s.reason === "below_threshold");
  return (
    <section className="panel recommendations">
      <h2 ref={request.heading} tabIndex={-1}>
        Recommended items
      </h2>
      <Feedback
        panel="recommended items"
        {...request}
        loading="Checking counter items…"
      />
      {request.data?.purchases.map((entry) => (
        <Purchase key={entry.item.id} entry={entry} />
      ))}
      {skippedBuys.length > 0 && (
        <section className="skipped">
          <h3>Skipped purchases</h3>
          {skippedBuys.map(explain)}
        </section>
      )}
      {minor.length > 0 && (
        <Collapsible.Root>
          <Collapsible.Trigger>
            {request.data?.purchases.length
              ? "Other threats considered"
              : "Threats considered"}
          </Collapsible.Trigger>
          <Collapsible.Panel>{minor.map(explain)}</Collapsible.Panel>
        </Collapsible.Root>
      )}
    </section>
  );
}

function FitNotes({
  notes,
  heroes,
  path,
}: {
  notes: Schema["FitNote"][];
  heroes: Hero[];
  path: Schema["RankedBuild"]["item_path"];
}) {
  const items = new Map(
    path.flatMap((section) =>
      section.items.map((item) => [item.item_id, item.name] as const),
    ),
  );
  function names(ids: number[], later: number[] = []) {
    return ids
      .map(
        (id) =>
          (heroes.find((h) => h.id === id)?.name ?? "Unknown hero") +
          (later.includes(id) ? " (after an upgrade)" : ""),
      )
      .join(", ");
  }
  function coverage(targets: number[], answer: Schema["FitAnswer"]) {
    const missed = targets.filter((id) => !answer.enemy_ids.includes(id));
    if (missed.length >= answer.enemy_ids.length) {
      return names(answer.enemy_ids, answer.after_upgrade);
    }
    const scope = missed.length ? `All except ${names(missed)}` : "All";
    return answer.after_upgrade?.length
      ? `${scope} (${names(answer.after_upgrade)} after an upgrade)`
      : scope;
  }
  return (
    <div className="fit">
      <small>Enemy fit</small>
      {!notes.length && <p>No matchup notes available.</p>}
      {notes.map((note) => (
        <div key={note.need}>
          <p>
            <b>{needLabel(note.need)}</b> from{" "}
            {names(note.enemy_ids, note.after_upgrade)}
          </p>
          {note.answers.map((answer) => (
            <p key={answer.item_id}>
              {items.get(answer.item_id) ?? "Unknown item"}
              {answer.optional && " (optional)"} ·{" "}
              {coverage(note.enemy_ids, answer)}
            </p>
          ))}
          {!!note.unanswered.length && (
            <p>No confirmed answer to {names(note.unanswered)}.</p>
          )}
        </div>
      ))}
      {notes.some((n) => n.unanswered.length > 0) && (
        <p>
          No confirmed answer means we couldn’t verify one. The build may still
          have one.
        </p>
      )}
    </div>
  );
}

function Build({
  build,
  old,
  fit,
  heroes,
}: {
  build: Schema["RankedBuild"];
  old: boolean;
  fit?: Schema["RankedBuild"] | null;
  heroes: Hero[];
}) {
  const { ability_order, item_path } = build;
  return (
    <article className="buildRow">
      <Collapsible.Root>
        <div className="buildSummary">
          <Collapsible.Trigger className="buildTrigger">
            <span className="buildName">{build.name}</span>
            <span className="badges">
              {build.proven && <b className="up">Proven</b>}
              {old && <span className="tag">Old</span>}
            </span>
            <span>{(build.win_rate * 100).toFixed(1)}% wins</span>
            <span>{build.matches.toLocaleString("en-US")} games</span>
            <span>{build.players.toLocaleString("en-US")} players</span>
          </Collapsible.Trigger>
          <BuildId id={build.build_id} />
        </div>
        <Collapsible.Panel className="buildBody">
          <p>{build.reason}</p>
          {build.outdated.map((note) => (
            <p key={note}>{note}</p>
          ))}
          {fit === null && <p>No matchup notes available for this build.</p>}
          {fit && (
            <FitNotes heroes={heroes} path={fit.item_path} notes={fit.fit} />
          )}

          <small>Ability order</small>
          <p>
            {ability_order
              .map((a) =>
                a.unlock ? "Unlock " + a.name : a.name + " +" + a.cost + " AP",
              )
              .join(" → ") || "No ability order listed."}
          </p>
          <small>Item path</small>
          {!item_path.length && <p>No items listed.</p>}
          {item_path.map((section, i) => (
            <p key={i} className="pathSection">
              <b>
                {section.name} {section.optional && "(optional)"}
              </b>{" "}
              {section.items.map((item, j) => (
                <span key={j}>
                  {j > 0 && " · "}
                  {item.name}
                  {!item.available && (
                    <strong className="down"> (unavailable)</strong>
                  )}
                </span>
              ))}
            </p>
          ))}
        </Collapsible.Panel>
      </Collapsible.Root>
    </article>
  );
}

export function CommunityBuilds({
  heroes,
  heroId,
  enemies,
}: {
  heroes: Hero[];
  heroId: number;
  enemies?: number[];
}) {
  const [fit, setFit] = useState(false);
  const request = useBuilds(heroId);
  const ranking = request.data;
  const showFit = fit && !!enemies?.length && !!ranking?.builds.length;
  const matchup = useBuilds(heroId, enemies, showFit);
  return (
    <section className="panel recommendations">
      <h2 ref={request.heading} tabIndex={-1}>
        Community builds
      </h2>
      <p>Ranked by win rate and player count.</p>
      <Feedback
        panel="builds"
        {...request}
        loading="Loading builds… This can take a few seconds."
      />
      {ranking && ranking.builds.length > 0 && (
        <>
          {ranking.average_win_rate !== null && (
            <p>
              Hero average with community builds ·{" "}
              {(ranking.average_win_rate * 100).toFixed(1)}% wins
            </p>
          )}
          {!!enemies?.length && (
            <Toggle pressed={fit} onPressedChange={setFit}>
              Enemy fit
            </Toggle>
          )}
          {showFit && (
            <>
              <h3 className="srOnly" ref={matchup.heading} tabIndex={-1}>
                Enemy fit by build
              </h3>
              <Feedback
                panel="enemy fit"
                {...matchup}
                warnings={matchup.data?.warnings.filter(
                  (warning) => !ranking.warnings.includes(warning),
                )}
                loading="Checking enemy fit…"
              />
            </>
          )}
          <p>{ranking.caveat}</p>
          {ranking.builds.map((build) => (
            <Build
              key={build.build_id}
              heroes={heroes}
              build={build}
              old={build.last_updated < ranking.major_patch}
              fit={
                showFit && matchup.data?.status === "ready"
                  ? (matchup.data.builds.find(
                      (entry) => entry.build_id === build.build_id,
                    ) ?? null)
                  : undefined
              }
            />
          ))}
        </>
      )}
    </section>
  );
}
