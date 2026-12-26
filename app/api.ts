// A static deployment has no Next.js proxy. Never send URLs to an unconfigured host.
export async function apiFetch(path: string, init?: RequestInit) {
  const origin = process.env.NEXT_PUBLIC_API_ORIGIN || "";
  if (process.env.NEXT_PUBLIC_STATIC_SITE === "true" && !origin) {
    throw Error(
      "Website analysis is offline until the analysis server is connected.",
    );
  }
  return fetch(origin + "/api/" + path, init);
}
