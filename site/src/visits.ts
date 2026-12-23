const MEASUREMENT = 'G-FCWN4RPM85';
const HOME = '.leonardopizzoquero.dev';

/** Counts visits with Google Analytics, on the author's own site only: copies hosted elsewhere stay silent. */
export function countVisits(host: string = location.hostname): boolean {
  if (!host.endsWith(HOME)) return false;
  const script = document.createElement('script');
  script.async = true;
  script.src = `https://www.googletagmanager.com/gtag/js?id=${MEASUREMENT}`;
  document.head.append(script);
  const layer = ((window as { dataLayer?: unknown[] }).dataLayer ??= []);
  // gtag.js reads the `arguments` object itself, not an array.
  function gtag(..._values: unknown[]) {
    // eslint-disable-next-line prefer-rest-params
    layer.push(arguments);
  }
  gtag('js', new Date());
  gtag('config', MEASUREMENT);
  return true;
}
