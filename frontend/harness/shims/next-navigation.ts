import { navigate, usePath } from "./router-store";

export const usePathname = (): string => usePath();
export const useRouter = () => ({ push: (h: string) => navigate(h), replace: (h: string) => navigate(h, true), back: () => window.history.back() });
