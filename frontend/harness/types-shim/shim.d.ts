// MINIMAL stand-in typings used ONLY by harness/typecheck.mjs when @types/react and next are not installed.
// They are deliberately lenient on DOM attribute typing; project code is still checked in strict mode against them.
interface ShimAttrs { [k: string]: any; onClick?: (e: any) => void; onKeyDown?: (e: any) => void; onChange?: (e: any) => void; onSubmit?: (e: any) => void; onClose?: (e: any) => void; onPointerMove?: (e: any) => void; onPointerLeave?: (e: any) => void; onPointerDown?: (e: any) => void; onDragOver?: (e: any) => void; onDragLeave?: (e: any) => void; onDrop?: (e: any) => void; onInput?: (e: any) => void; onFocus?: (e: any) => void; onBlur?: (e: any) => void }
interface ShimReactElementBase { type: unknown; props: unknown; key: string | number | null }
declare module "react" {
  export type Key = string | number;
  export interface ReactElement<P = unknown, T = unknown> extends ShimReactElementBase { type: T; props: P }
  export type ReactNode = ReactElement | string | number | boolean | null | undefined | Iterable<ReactNode>;
  export type Dispatch<A> = (v: A) => void;
  export type SetStateAction<S> = S | ((prev: S) => S);
  export interface RefObject<T> { current: T | null }
  export interface MutableRefObject<T> { current: T }
  export type Ref<T> = ((i: T | null) => void) | RefObject<T> | null;
  export type ForwardedRef<T> = ((i: T | null) => void) | MutableRefObject<T | null> | null;
  export type RefAttributes<T> = { ref?: Ref<T>; key?: Key };
  export type PropsWithoutRef<P> = P extends unknown ? Omit<P, "ref"> : P;
  export interface Context<T> { Provider: (props: { value: T; children?: ReactNode }) => ReactElement | null }
  export type CSSProperties = { [k: string]: string | number | undefined };
  export interface SyntheticEvent<T = Element, E = Event> { currentTarget: T; target: EventTarget; nativeEvent: E; preventDefault(): void; stopPropagation(): void; defaultPrevented: boolean }
  export interface MouseEvent<T = Element> extends SyntheticEvent<T, globalThis.MouseEvent> { button: number; metaKey: boolean; ctrlKey: boolean; shiftKey: boolean; altKey: boolean; clientX: number; clientY: number }
  export interface KeyboardEvent<T = Element> extends SyntheticEvent<T, globalThis.KeyboardEvent> { key: string }
  export interface ChangeEvent<T = Element> extends SyntheticEvent<T> { target: EventTarget & T }
  export type FormEvent<T = Element> = SyntheticEvent<T>;
  export interface DragEvent<T = Element> extends SyntheticEvent<T, globalThis.DragEvent> { dataTransfer: DataTransfer }
  export interface PointerEvent<T = Element> extends MouseEvent<T> { pointerId: number }
  type H<T> = (e: any) => void;
  export interface DOMAttributes<T> {
    children?: ReactNode; className?: string; style?: CSSProperties; id?: string; title?: string; role?: string; tabIndex?: number; key?: Key; ref?: Ref<T>;
    hidden?: boolean; lang?: string; dangerouslySetInnerHTML?: { __html: string };
    onClick?: (e: MouseEvent<T>) => void; onKeyDown?: (e: KeyboardEvent<T>) => void; onChange?: (e: ChangeEvent<T>) => void; onSubmit?: (e: SyntheticEvent<T>) => void;
    onFocus?: H<T>; onBlur?: H<T>; onInput?: H<T>; onClose?: H<T>; onDragOver?: (e: DragEvent<T>) => void; onDragLeave?: (e: DragEvent<T>) => void; onDrop?: (e: DragEvent<T>) => void;
    onPointerMove?: (e: PointerEvent<T>) => void; onPointerLeave?: (e: PointerEvent<T>) => void; onPointerDown?: (e: PointerEvent<T>) => void;
    [k: `aria-${string}`]: string | number | boolean | undefined; [k: `data-${string}`]: string | number | boolean | undefined;
  }
  export interface HTMLAttributes<T> extends DOMAttributes<T> {}
  export interface ButtonHTMLAttributes<T> extends HTMLAttributes<T> { type?: "button" | "submit" | "reset"; disabled?: boolean; name?: string; value?: string | number }
  export interface InputHTMLAttributes<T> extends HTMLAttributes<T> {
    type?: string; value?: string | number; defaultValue?: string | number; checked?: boolean; disabled?: boolean; placeholder?: string; min?: number | string; max?: number | string; step?: number | string;
    name?: string; accept?: string; multiple?: boolean; required?: boolean; autoComplete?: string; spellCheck?: boolean; maxLength?: number; htmlFor?: string; inputMode?: string; readOnly?: boolean;
  }
  export interface TextareaHTMLAttributes<T> extends HTMLAttributes<T> { value?: string; placeholder?: string; rows?: number; disabled?: boolean; spellCheck?: boolean; name?: string; maxLength?: number }
  export interface SelectHTMLAttributes<T> extends HTMLAttributes<T> { value?: string | number; disabled?: boolean; name?: string }
  export interface AnchorHTMLAttributes<T> extends HTMLAttributes<T> { href?: string; target?: string; rel?: string; download?: string }
  export type FC<P = {}> = (props: P) => ReactElement | null;
  export type ComponentType<P = {}> = (props: P) => ReactElement | null;
  export function useState<S>(init: S | (() => S)): [S, Dispatch<SetStateAction<S>>];
  export function useEffect(effect: () => void | (() => void), deps?: ReadonlyArray<unknown>): void;
  export function useLayoutEffect(effect: () => void | (() => void), deps?: ReadonlyArray<unknown>): void;
  export function useMemo<T>(f: () => T, deps: ReadonlyArray<unknown>): T;
  export function useCallback<F extends (...a: never[]) => unknown>(f: F, deps: ReadonlyArray<unknown>): F;
  export function useRef<T>(initial: T): MutableRefObject<T>;
  export function useRef<T>(initial: T | null): RefObject<T>;
  export function useRef<T = undefined>(): MutableRefObject<T | undefined>;
  export function useId(): string;
  export function useContext<T>(c: Context<T>): T;
  export function createContext<T>(d: T): Context<T>;
  export function useSyncExternalStore<T>(sub: (cb: () => void) => () => void, get: () => T, server?: () => T): T;
  export function forwardRef<T, P = {}>(render: (props: P, ref: ForwardedRef<T>) => ReactNode): (props: PropsWithoutRef<P> & RefAttributes<T>) => ReactElement | null;
}
declare module "react-dom/client" { export function createRoot(el: Element): { render(n: import("react").ReactNode): void } }
declare module "next/link" { import type { AnchorHTMLAttributes, ReactNode } from "react"; export default function Link(p: { href: string; children?: ReactNode } & AnchorHTMLAttributes<HTMLAnchorElement>): import("react").ReactElement | null }
declare module "next/navigation" { export function usePathname(): string; export function useRouter(): { push(h: string): void; replace(h: string): void; back(): void } }
declare module "next" { export interface Metadata { title?: string | { default: string; template: string }; description?: string } export interface Viewport { width?: string; initialScale?: number } }
declare module "*.css";
declare namespace JSX {
  interface Element extends ShimReactElementBase {}
  interface IntrinsicAttributes { key?: string | number }
  interface IntrinsicElements { [name: string]: ShimAttrs }
  interface ElementChildrenAttribute { children: {} }
}
declare const process: { env: Record<string, string | undefined> };
