import { apiFetch } from "./api";
import {
  Check,
  Circle,
  CircleAlert,
  LoaderCircle,
  Minus,
  Monitor,
  Smartphone,
  Tablet,
} from "lucide-react";
import { motion } from "framer-motion";
import type { Audit } from "./insights";
import type { Report } from "./report";

export function DeviceIcon({ device }: { device: string }) {
  const Icon =
    device === "Mobile" ? Smartphone : device === "Tablet" ? Tablet : Monitor;
  return <Icon aria-hidden="true" />;
}

type State = "pending" | "running" | "done" | "unavailable" | "skipped";
export type Task = { label: string; state: State };
const icons = {
  pending: Circle,
  running: LoaderCircle,
  done: Check,
  unavailable: CircleAlert,
  skipped: Minus,
};

export function Progress({ tasks }: { tasks: Task[] }) {
  const count = tasks.filter((t) => t.state === "done").length;
  return (
    <motion.section
      className="progress"
      role="status"
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
    >
      <div className="progressTitle">
        <strong>
          {tasks.length === 2 ? "Analyzing website" : "Generating report"}
        </strong>
        <span>
          {count} of {tasks.length} complete
        </span>
      </div>
      <div className="segments" aria-hidden="true">
        {tasks.map((t) => (
          <i key={t.label} data-state={t.state} />
        ))}
      </div>
      {tasks.map(({ label, state }) => {
        const Icon = icons[state];
        return (
          <div className="step" data-state={state} key={label}>
            <Icon
              aria-hidden="true"
              className={state === "running" ? "animate-spin" : ""}
            />
            {label}
            <span>{state}</span>
          </div>
        );
      })}
    </motion.section>
  );
}

type Message =
  | { event: "tasks"; data: Task[] }
  | {
      event: "views";
      data: {
        objective: string;
        views: Report["sites"][number]["views"];
        audits: Audit[] | null;
      };
    }
  | { event: "seo"; data: Audit };

// POST keeps URLs and private brief fields out of query strings and access logs.
export async function stream<T>(
  path: string,
  body: unknown,
  onEvent: (message: Message) => void,
): Promise<T> {
  const response = await apiFetch(path + "/stream", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    },
    body: JSON.stringify(body),
  });
  if (!response.ok || !response.body) {
    const problem = await response.json().catch(() => null);
    throw Error(
      typeof problem?.detail === "string"
        ? problem.detail
        : "Could not start analysis. Check the URL and try again.",
    );
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += value;
      let end;
      while ((end = buffer.indexOf("\n\n")) >= 0) {
        const block = buffer.slice(0, end);
        buffer = buffer.slice(end + 2);
        if (block.startsWith(":")) continue;
        const [name, payload] = block.split("\n");
        const event = name.slice(7);
        const data = JSON.parse(payload.slice(6));
        if (event === "error") throw Error(data);
        if (event === "done") return data;
        if (event === "tasks" || event === "views" || event === "seo")
          onEvent({ event, data });
      }
    }
    throw Error("Analysis was interrupted. Please retry.");
  } finally {
    await reader.cancel().catch(() => {});
  }
}
