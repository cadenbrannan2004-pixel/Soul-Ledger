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
  const retryable =
    error ||
    data?.status === "insufficient_evidence" ||
    data?.status === "unavailable" ||
    warnings.length > 0;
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
      <h2>Buy plan</h2>
      <Feedback
        panel="buy plan"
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

function Build({
  build,
  old,
  fit,
}: {
  build: Schema["RankedBuild"];
  old: boolean;
  fit?: Schema["FitNote"][];
}) {
  const { ability_order, item_path } = build;
  return (
    <article>
      <h3>{build.name}</h3>
      <BuildId id={build.build_id} />
      <p>
        {build.proven && <b className="up">Proven · </b>}
        {build.reason.replace(/, a cautious lead of .*$/, ".")}
      </p>
      {old && <span className="tag">Old</span>}
      {build.outdated.map((note) => (
        <p key={note}>{note}</p>
      ))}
      {fit && (
        <div className="fit">
          <small>Enemy fit</small>
          {fit.length === 0 && <p>No matchup notes available.</p>}
          {fit.map((note) => (
            <p key={note.need}>
              <b>{needLabel(note.need)}</b>
              {/* Keep the API’s target and upgrade notes, omit numeric cutoffs. */}
              {note.text
                .slice(note.need.length)
                .replace(
                  /: (?!No confirmed answer)/,
                  " — answered in this build by ",
                )
                .replace(/ \(looked for .*?\)\.$/, ".")}
            </p>
          ))}
          {fit.some((n) => n.unanswered.length > 0) && (
            <p>
              No confirmed answer means we couldn’t verify one. The build may
              still have one.
            </p>
          )}
        </div>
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
    </article>
  );
}

export function CommunityBuilds({
  heroId,
  enemies,
}: {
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
      <h2>Community builds</h2>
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
            <Feedback
              panel="enemy fit"
              {...matchup}
              warnings={matchup.data?.warnings.filter(
                (warning) => !ranking.warnings.includes(warning),
              )}
              loading="Checking enemy fit…"
            />
          )}
          <p>{ranking.caveat}</p>
          {ranking.builds.map((build) => (
            <Build
              key={build.build_id}
              build={build}
              old={build.last_updated < ranking.major_patch}
              fit={
                showFit && matchup.data?.status === "ready"
                  ? (matchup.data.builds.find(
                      (entry) => entry.build_id === build.build_id,
                    )?.fit ?? [])
                  : undefined
              }
            />
          ))}
        </>
      )}
    </section>
  );
}
