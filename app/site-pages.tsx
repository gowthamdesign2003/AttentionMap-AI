type Entry = {
  url: string;
  label: string;
  token?: string;
  seo?: number;
  alignment?: Record<string, number | null>;
};
export type Navigation = { pages: Entry[]; devices: string[] };

function Range({
  label,
  pages,
  score,
  unit,
}: {
  label: string;
  pages: Entry[];
  score: (item: Entry) => number | null | undefined;
  unit: string;
}) {
  const measured = pages
    .flatMap((page) => {
      const value = score(page);
      return value == null ? [] : [{ page, value }];
    })
    .sort((a, b) => b.value - a.value);
  if (measured.length < 2) return null;
  const top = measured[0].value,
    low = measured[measured.length - 1].value;
  const names = (value: number) =>
    measured
      .filter((m) => m.value === value)
      .map((m) => m.page.label)
      .join(", ");
  return (
    <div className="siteRange">
      <b>{label}</b>
      {top === low ? (
        <p>
          All scored pages tied at {top}
          {unit}
        </p>
      ) : (
        <>
          <p>
            Strongest · {names(top)}{" "}
            <b>
              {top}
              {unit}
            </b>
          </p>
          <p>
            Weakest · {names(low)}{" "}
            <b>
              {low}
              {unit}
            </b>
          </p>
        </>
      )}
    </div>
  );
}

export function SitePages({
  navigation,
  index,
  device,
  disabled,
  choose,
}: {
  navigation: Navigation;
  index: number;
  device: string;
  disabled: boolean;
  choose: (index: number) => void;
}) {
  const { pages } = navigation;
  const analyzed = pages.filter((p) => p.token);
  return (
    <section className="sitePages">
      <label>
        Website page
        <select
          value={index}
          disabled={disabled}
          onChange={(e) => choose(Number(e.target.value))}
        >
          {pages.map((p, i) => (
            <option key={p.url} value={i}>
              {p.label} · {new URL(p.url).pathname}
              {p.token ? " · Analyzed" : ""}
            </option>
          ))}
        </select>
      </label>
      <details open={analyzed.length > 1}>
        <summary>
          Website intelligence · {analyzed.length} of {pages.length} analyzed
        </summary>
        {analyzed.length < 2 ? (
          <p>
            Choose another page to compare results. New pages are analyzed when
            selected.
          </p>
        ) : (
          <>
            <Range
              label="SEO"
              pages={analyzed}
              score={(p) => p.seo}
              unit="/100"
            />
            <Range
              label={device + " attention alignment"}
              pages={analyzed}
              score={(p) => p.alignment?.[device]}
              unit="%"
            />
            {analyzed.some((p) => p.alignment?.[device] == null) && (
              <p>
                Pages without an alignment score are excluded from that
                comparison.
              </p>
            )}
          </>
        )}
      </details>
    </section>
  );
}
