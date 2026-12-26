// Only a locally launched tab can use the private demo. Keep the key out of
// share links, query strings, builds and persistent browser storage.
export function connectDemo() {
  if (
    process.env.NEXT_PUBLIC_STATIC_SITE !== "true" ||
    process.env.NEXT_PUBLIC_API_ORIGIN
  )
    return;
  const key = location.hash.match(/^#mac=([a-f0-9]{64})$/)?.[1];
  if (!key) return;
  history.replaceState(null, "", location.pathname + location.search);
  sessionStorage.setItem("mac-demo", key);
}

export async function apiFetch(path: string, init?: RequestInit) {
  if (process.env.NEXT_PUBLIC_API_ORIGIN)
    return fetch(process.env.NEXT_PUBLIC_API_ORIGIN + "/api/" + path, {
      ...init,
      credentials: "omit",
      redirect: "error",
      referrerPolicy: "no-referrer",
    });
  if (process.env.NEXT_PUBLIC_STATIC_SITE !== "true")
    return fetch("/api/" + path, init);

  const key = sessionStorage.getItem("mac-demo");
  if (!key)
    throw Error(
      "Private demo. Open http://127.0.0.1:8310 on the Mac running AttentionMap AI.",
    );
  const headers = new Headers(init?.headers);
  headers.set("Authorization", "Bearer " + key);
  try {
    const response = await fetch("http://127.0.0.1:8310/api/" + path, {
      ...init,
      headers,
      credentials: "omit",
      redirect: "error",
      referrerPolicy: "no-referrer",
    });
    if (response.status !== 401) return response;
  } catch {
    throw Error(
      "Cannot reach the Mac. Allow local network access or use http://127.0.0.1:3100 on that Mac.",
    );
  }
  throw Error(
    "Demo session expired. Reopen http://127.0.0.1:8310 on your Mac.",
  );
}
