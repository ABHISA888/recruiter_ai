const LOOPBACK_HOSTS = new Set(['localhost', '127.0.0.1', '[::1]', '::1']);

export function isLocalPracticeMode(hostnameOverride?: string): boolean {
  const envFlag = import.meta.env.VITE_PRACTICE_MODE;
  if (envFlag === 'false') {
    return false;
  }
  if (envFlag === 'true') {
    return true;
  }
  if (typeof window === 'undefined') {
    return false;
  }
  const hostname = (hostnameOverride ?? window.location.hostname).toLowerCase();
  return LOOPBACK_HOSTS.has(hostname);
}
