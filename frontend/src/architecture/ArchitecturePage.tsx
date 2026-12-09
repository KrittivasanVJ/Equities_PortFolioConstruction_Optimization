/**
 * The Architecture page: the application's components and where each one runs (view 1), and
 * every request it makes, drawn call by call, with the code of each call (view 2).
 *
 * The view, the request and the component in focus are kept in the address
 * (?view=requests&request=analysis&focus=engine), so a reload or a shared link opens the same
 * diagram.
 */
import { useSearchParams } from "react-router";
import { SegmentedControl } from "../components/SegmentedControl";
import { COMPONENTS, type ComponentId } from "../content/architecture/components";
import { FLOWS } from "../content/architecture/flows";
import { ARCHITECTURE_PAGE as TEXT } from "../content/architecture/page";
import styles from "./ArchitecturePage.module.css";
import { ComponentsView } from "./ComponentsView";
import { RequestsView } from "./RequestsView";

type View = "components" | "requests";

const isComponent = (value: string | null): value is ComponentId =>
  value !== null && Object.hasOwn(COMPONENTS, value);

export function ArchitecturePage() {
  const [params, setParams] = useSearchParams();
  const view: View = params.get("view") === "requests" ? "requests" : "components";
  const flow = FLOWS.find((f) => f.id === params.get("request")) ?? FLOWS[0];
  const focusParam = params.get("focus");
  const focus = isComponent(focusParam) ? focusParam : null;

  const go = (next: { view: View; request?: string; focus?: ComponentId | null }) => {
    const query = new URLSearchParams({ view: next.view });
    if (next.view === "requests") query.set("request", next.request ?? flow.id);
    const kept = next.focus === undefined ? focus : next.focus;
    if (kept) query.set("focus", kept);
    setParams(query, { replace: true });
  };

  return (
    <article className={styles.page}>
      <header className={styles.header}>
        <p className={styles.eyebrow}>{TEXT.eyebrow}</p>
        <h1 className={styles.title}>{TEXT.title}</h1>
        <p className={styles.lead}>{TEXT.lead}</p>
      </header>

      <SegmentedControl<View>
        label="Diagram"
        size="lg"
        value={view}
        onChange={(next) => go({ view: next })}
        options={[
          { value: "components", ...TEXT.views.components },
          { value: "requests", ...TEXT.views.requests },
        ]}
      />

      {view === "components" ? (
        <ComponentsView
          selected={focus}
          onSelect={(id) => go({ view: "components", focus: id })}
          onShowCalls={(id) => {
            go({ view: "requests", request: "analysis", focus: id });
            window.scrollTo(0, 0);
          }}
        />
      ) : (
        <RequestsView
          flow={flow}
          focus={focus}
          onFlow={(id) => go({ view: "requests", request: id })}
          onClearFocus={() => go({ view: "requests", focus: null })}
        />
      )}
    </article>
  );
}
