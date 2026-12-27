const b = import.meta.env.BASE_URL.replace(/\/$/, '');
export const to = (path: string) => b + path;
export const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
