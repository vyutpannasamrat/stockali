"use client"

import * as React from "react"
import { forwardRef, createElement, type SVGAttributes, type ForwardRefExoticComponent, type RefAttributes } from "react"
import { cn } from "@/lib/utils"

/* -------------------------------------------------------------------------------------------------
 * Types
 * -----------------------------------------------------------------------------------------------*/

export interface ProductVariantOption {
  value: string
  /** Read aloud and shown next to the group name: "Sage", "EU 42". */
  label: string
  /** Any CSS color. Makes the option a swatch. */
  swatch?: string
  /** `false` keeps the option visible but unavailable. */
  available?: boolean
}

export interface ProductVariantGroup {
  /** "Color", "Size". Also the key in the selection. */
  name: string
  options: ProductVariantOption[]
}

export type ProductStock = "in-stock" | "low-stock" | "out-of-stock" | "preorder"

export type ProductCartState = "idle" | "adding" | "added"

/** Every word the card shows or announces. Pass any of them through `labels` to translate. */
export interface ProductCardLabels {
  inStock: string
  lowStock: string
  onlyLeft: (count: number) => string
  outOfStock: string
  preorder: string
  soldOutOption: (option: string) => string
  rated: string
  reviews: string
  salePrice: string
  regularPrice: string
  percentOff: (percent: number) => string
  compare: string
  addToCart: string
  selectOption: (group: string) => string
  adding: string
  addedToCart: string
  addingToCart: string
  addAnother: string
  addedAnnouncement: (title: string) => string
  cartError: string
  unavailable: string
  retry: string
  noProduct: string
  noMatch: string
}

export interface ProductCardProps extends Omit<React.ComponentProps<"div">, "title" | "children"> {
  title?: string
  description?: string
  merchant?: string
  href?: string
  image?: string
  imageAlt?: string
  /** A short label on the image: "Best match", "Lowest price". */
  badge?: string
  /** Regular price in major units. */
  price?: number
  /** Discounted price. The regular price is struck through next to it. */
  salePrice?: number
  currency?: string
  locale?: string
  /** Out of 5. */
  rating?: number
  reviewCount?: number
  variants?: ProductVariantGroup[]
  /** Controlled selection by group name. */
  selection?: Record<string, string>
  defaultSelection?: Record<string, string>
  onSelectionChange?: (selection: Record<string, string>) => void
  stock?: ProductStock
  /** Units left. Shown for `low-stock`. */
  stockCount?: number
  /** Informational line such as demand tier or pickup availability. */
  shipping?: string
  /** Return a promise to show progress. A rejection shows an error and keeps the button. */
  onAddToCart?: (selection: Record<string, string>) => unknown | Promise<unknown>
  /** Controlled cart state. */
  cartState?: ProductCartState
  /** Show the compare checkbox. On when `compared` or `onComparedChange` is set. */
  comparable?: boolean
  compared?: boolean
  defaultCompared?: boolean
  onComparedChange?: (compared: boolean) => void
  layout?: "grid" | "list"
  loading?: boolean
  error?: React.ReactNode
  onRetry?: () => void
  empty?: React.ReactNode
  /** Optional custom footer content (e.g. a navigation link). */
  footerSlot?: React.ReactNode
  /** Translate or reword any text the card shows or announces. */
  labels?: Partial<ProductCardLabels>
}

const DEFAULT_LABELS: ProductCardLabels = {
  inStock: "In stock",
  lowStock: "Low stock",
  onlyLeft: (count) => `Only ${count} left`,
  outOfStock: "Out of stock",
  preorder: "Pre-order",
  soldOutOption: (option) => `${option}, sold out`,
  rated: "Rated",
  reviews: "reviews",
  salePrice: "Sale price",
  regularPrice: "Regular price",
  percentOff: (percent) => `${percent}% off`,
  compare: "Compare",
  addToCart: "Add to list",
  selectOption: (group) => `Select ${group.replace(/\s*\(.*\)$/, "").toLowerCase()}`,
  adding: "Adding",
  addedToCart: "Added to list",
  addingToCart: "Adding to shopping list",
  addAnother: "Added to list, add another",
  addedAnnouncement: (title) => `${title} added to shopping list`,
  cartError: "Not added. Please sign in as a customer and try again.",
  unavailable: "Product unavailable",
  retry: "Try again",
  noProduct: "No product found",
  noMatch: "Nothing matched. Try a wider price range or fewer filters.",
}

/* -------------------------------------------------------------------------------------------------
 * ProductCard (styled with native STOCKALI shadcn/Tailwind theme tokens)
 * -----------------------------------------------------------------------------------------------*/

const surface =
  "text-sm leading-5 tracking-tight text-card-foreground rounded-xl bg-card border border-border shadow-sm flex min-w-0"

interface IconProps extends SVGAttributes<SVGSVGElement> {
  size?: number | string
  strokeWidth?: number | string
  absoluteStrokeWidth?: boolean
  color?: string
  title?: string
}

type Icon = ForwardRefExoticComponent<IconProps & RefAttributes<SVGSVGElement>>
type IconElement = "path" | "circle" | "rect" | "ellipse" | "line" | "polyline" | "polygon"
type IconNode = ReadonlyArray<readonly [IconElement, Readonly<Record<string, string>>]>

const toPascal = (name: string): string =>
  name
    .split("-")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join("")

function createIcon(name: string, iconNode: IconNode): Icon {
  const Component = forwardRef<SVGSVGElement, IconProps>(function StockaliCardIcon(
    {
      size = 24,
      strokeWidth = 1.5,
      absoluteStrokeWidth = false,
      color = "currentColor",
      title,
      className,
      children,
      ...rest
    },
    ref,
  ) {
    const stroke = absoluteStrokeWidth
      ? (Number(strokeWidth) * 24) / Number.parseFloat(String(size))
      : strokeWidth
    const labelled = Boolean(title || rest["aria-label"] || rest["aria-labelledby"])
    return createElement(
      "svg",
      {
        ref,
        xmlns: "http://www.w3.org/2000/svg",
        width: size,
        height: size,
        viewBox: "0 0 24 24",
        fill: "none",
        stroke: color,
        strokeWidth: stroke,
        strokeLinecap: "round",
        strokeLinejoin: "round",
        "data-slot": "icon",
        className: className ? `stockali-icon-${name} ${className}` : `stockali-icon-${name}`,
        ...(labelled ? { role: "img" } : { "aria-hidden": true }),
        ...rest,
      },
      title ? createElement("title", null, title) : null,
      ...iconNode.map(([tag, attrs], i) => createElement(tag, { key: i, ...attrs })),
      children,
    )
  })
  Component.displayName = `${toPascal(name)}Icon`
  return Component
}

const CircleAlertIcon: Icon = /* @__PURE__ */ createIcon("circle-alert", [
  ["path", { d: "M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0" }],
  ["path", { d: "M12 7.75v5" }],
  ["path", { d: "M12 16.25h.01" }],
])

const RotateCcwIcon: Icon = /* @__PURE__ */ createIcon("rotate-ccw", [
  ["path", { d: "M5.49 17.46A8.5 8.5 0 1 0 6.54 5.49" }],
  ["path", { d: "m8.21 8.65-2.94-.26a2 2 0 0 1-1.82-2.16l.26-2.94" }],
])

const SearchXIcon: Icon = /* @__PURE__ */ createIcon("search-x", [
  ["path", { d: "M4 10.75a6.75 6.75 0 1 0 13.5 0 6.75 6.75 0 1 0-13.5 0" }],
  ["path", { d: "m15.75 15.75 4.5 4.5" }],
  ["path", { d: "m8.25 8.25 5 5" }],
  ["path", { d: "m13.25 8.25-5 5" }],
])

const ShoppingCartIcon: Icon = /* @__PURE__ */ createIcon("shopping-cart", [
  ["path", { d: "M2.5 3.5h.98a1.25 1.25 0 0 1 1.22 1l2.06 10.29A1.5 1.5 0 0 0 8.23 16H18.5" }],
  ["path", { d: "M5.25 6.5h13.93a1.25 1.25 0 0 1 1.22 1.53l-.93 4a1.25 1.25 0 0 1-1.21.97H6.5" }],
  ["path", { d: "M7 20a1.5 1.5 0 1 0 3 0 1.5 1.5 0 1 0-3 0" }],
  ["path", { d: "M16 20a1.5 1.5 0 1 0 3 0 1.5 1.5 0 1 0-3 0" }],
])

const CheckIcon: Icon = /* @__PURE__ */ createIcon("check", [
  ["path", { d: "m4.5 12.75 3.23 3.23a2.5 2.5 0 0 0 3.54 0l8.48-8.48" }],
])

const ImageOffIcon: Icon = /* @__PURE__ */ createIcon("image-off", [
  ["path", { d: "m3.5 3.5 17 17" }],
  ["path", { d: "M6.64 3H18a3 3 0 0 1 3 3v11.36" }],
  ["path", { d: "M17.36 21H6a3 3 0 0 1-3-3V6.64" }],
  ["path", { d: "M13.75 8.5a1.75 1.75 0 1 0 3.5 0 1.75 1.75 0 1 0-3.5 0" }],
  ["path", { d: "m6.25 18 1.94-1.94a1.5 1.5 0 0 1 2.12 0L12.25 18" }],
])

const StarIcon: Icon = /* @__PURE__ */ createIcon("star", [
  ["path", { d: "m13.39 6.07.96 2.39a1 1 0 0 0 .86.62l2.57.18a1.5 1.5 0 0 1 .86 2.64l-1.97 1.66a1 1 0 0 0-.33 1.01l.63 2.5a1.5 1.5 0 0 1-2.26 1.63l-2.18-1.37a1 1 0 0 0-1.06 0L9.29 18.7a1.5 1.5 0 0 1-2.26-1.63l.63-2.5a1 1 0 0 0-.33-1.01L5.36 11.9a1.5 1.5 0 0 1 .86-2.64l2.57-.18a1 1 0 0 0 .86-.62l.96-2.39a1.5 1.5 0 0 1 2.78 0" }],
])

const TriangleAlertIcon: Icon = /* @__PURE__ */ createIcon("triangle-alert", [
  ["path", { d: "m13.74 4.64 6.95 12.17a2 2 0 0 1-1.74 2.99H5.05a2 2 0 0 1-1.74-2.99l6.95-12.17a2 2 0 0 1 3.48 0" }],
  ["path", { d: "M12 9.25V13" }],
  ["path", { d: "M12 16.25h.01" }],
])

const BanIcon: Icon = /* @__PURE__ */ createIcon("ban", [
  ["path", { d: "M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0" }],
  ["path", { d: "m7.76 7.76 8.48 8.48" }],
])

const ClockIcon: Icon = /* @__PURE__ */ createIcon("clock", [
  ["path", { d: "M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0" }],
  ["path", { d: "M12 6.75v4.26a1.75 1.75 0 0 0 .85 1.5l2.9 1.74" }],
])

const TruckIcon: Icon = /* @__PURE__ */ createIcon("truck", [
  ["path", { d: "M2.5 16.36a1.5 1.5 0 0 1 0-.11V6.5a2 2 0 0 1 2-2H12a2 2 0 0 1 2 2v1a1 1 0 0 0 1 1h2.07a1.5 1.5 0 0 1 1.13.51l2.92 3.31a1.5 1.5 0 0 1 .38 1v2.93a1.5 1.5 0 0 1 0 .11" }],
  ["path", { d: "M9.5 17.75a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0" }],
  ["path", { d: "M19.5 17.75a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0" }],
])

type ButtonVariant = "solid" | "outline" | "ghost" | "subtle"
type ButtonSize = "xs" | "sm" | "md" | "lg" | "icon-xs" | "icon-sm" | "icon-md" | "icon-lg"

interface ButtonProps extends React.ComponentProps<"button"> {
  variant?: ButtonVariant
  size?: ButtonSize
}

const base = cn(
  "inline-flex shrink-0 items-center justify-center gap-1.5 font-medium whitespace-nowrap select-none",
  "transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2",
  "active:scale-[0.98] disabled:pointer-events-none disabled:opacity-50",
  "[&_svg]:pointer-events-none [&_svg]:shrink-0",
)

const variants: Record<ButtonVariant, string> = {
  solid: "bg-primary text-primary-foreground hover:bg-primary/90",
  outline: "bg-card text-foreground border border-border hover:bg-muted",
  ghost: "text-muted-foreground hover:bg-muted hover:text-foreground",
  subtle: "bg-muted text-foreground hover:bg-muted/80",
}

const sizes: Record<ButtonSize, string> = {
  xs: "h-6 rounded-md px-2 text-xs [&_svg]:size-3.5",
  sm: "h-7 rounded-md px-2.5 text-xs [&_svg]:size-3.5",
  md: "h-9 rounded-lg px-3 text-sm [&_svg]:size-4",
  lg: "h-10 rounded-lg px-3.5 text-sm [&_svg]:size-4",
  "icon-xs": "size-6 rounded-md [&_svg]:size-3.5",
  "icon-sm": "size-7 rounded-md [&_svg]:size-3.5",
  "icon-md": "size-8 rounded-lg [&_svg]:size-4",
  "icon-lg": "size-9 rounded-lg [&_svg]:size-4",
}

function buttonVariants({
  variant = "ghost",
  size = "md",
}: {
  variant?: ButtonVariant
  size?: ButtonSize
} = {}) {
  return cn(base, variants[variant], sizes[size])
}

function Button({
  variant = "ghost",
  size = "md",
  type = "button",
  className,
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      data-slot="button"
      data-variant={variant}
      className={cn(buttonVariants({ variant, size }), className)}
      {...props}
    />
  )
}

function Spinner({ className, label }: { className?: string; label?: string }) {
  return (
    <svg
      viewBox="0 0 16 16"
      fill="none"
      role={label ? "img" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
      data-slot="spinner"
      className={cn("animate-spin size-3.5 shrink-0", className)}
    >
      <circle cx="8" cy="8" r="6.25" stroke="currentColor" strokeOpacity="0.2" strokeWidth="1.5" />
      <path
        d="M8 1.75A6.25 6.25 0 0 1 14.25 8"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
      />
    </svg>
  )
}

function VariantGroup({
  group,
  value,
  onChange,
  name,
  labels,
}: {
  group: ProductVariantGroup
  value?: string
  onChange: (value: string) => void
  name: string
  labels: ProductCardLabels
}) {
  const options = group.options.filter((o) => o?.value)
  const swatches = options.some((o) => o.swatch)
  const current = options.find((o) => o.value === value)
  return (
    <fieldset className="flex min-w-0 flex-col gap-1.5">
      <legend className="text-xs text-muted-foreground mb-1.5">
        {group.name}
        {current ? <span className="text-foreground font-medium">: {current.label}</span> : null}
      </legend>
      <div className="flex flex-wrap gap-1.5">
        {options.map((option) => {
          const unavailable = option.available === false
          const input = (
            <input
              type="radio"
              name={name}
              value={option.value}
              checked={option.value === value}
              disabled={unavailable}
              onChange={() => onChange(option.value)}
              aria-label={unavailable ? labels.soldOutOption(option.label) : option.label}
              className="peer absolute inset-0 size-full cursor-pointer appearance-none rounded-[inherit] outline-none disabled:cursor-not-allowed"
            />
          )
          return swatches ? (
            <label
              key={option.value}
              title={unavailable ? labels.soldOutOption(option.label) : option.label}
              className={cn(
                "relative grid size-7 place-items-center rounded-full transition-shadow duration-150",
                "has-[:checked]:ring-2 has-[:checked]:ring-primary",
                "has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-ring",
              )}
            >
              {input}
              <span
                aria-hidden="true"
                className={cn(
                  "pointer-events-none relative size-5 overflow-hidden rounded-full border border-border",
                  unavailable && "opacity-40",
                )}
                style={{ background: option.swatch }}
              >
                {unavailable ? (
                  <span className="bg-foreground absolute top-1/2 left-1/2 h-px w-[140%] -translate-x-1/2 -translate-y-1/2 -rotate-45" />
                ) : null}
              </span>
            </label>
          ) : (
            <label
              key={option.value}
              className={cn(
                "text-xs rounded-md text-foreground relative inline-flex h-7 min-w-9 items-center justify-center px-2 tabular-nums select-none",
                "border border-border hover:border-primary/50 transition-colors duration-150",
                "has-[:checked]:bg-muted has-[:checked]:border-primary has-[:checked]:font-semibold",
                "has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-ring",
                unavailable && "text-muted-foreground line-through opacity-60",
              )}
            >
              {input}
              <span aria-hidden="true" className="pointer-events-none">
                {option.label}
              </span>
            </label>
          )
        })}
      </div>
    </fieldset>
  )
}

function ProductImage({ src, alt, className }: { src?: string; alt?: string; className?: string }) {
  const [state, setState] = React.useState<"loading" | "loaded" | "error">(
    src ? "loading" : "error",
  )
  const ref = React.useRef<HTMLImageElement>(null)
  React.useEffect(() => {
    if (!src) {
      setState("error")
      return
    }
    if (ref.current?.complete && ref.current.naturalWidth > 0) {
      setState("loaded")
    }
  }, [src])
  return (
    <span className={cn("bg-muted relative block overflow-hidden", className)}>
      {src && state !== "error" ? (
        <img
          ref={ref}
          src={src}
          alt={alt ?? ""}
          loading="lazy"
          decoding="async"
          draggable={false}
          onLoad={() => setState("loaded")}
          onError={() => setState("error")}
          className={cn(
            "absolute inset-0 size-full object-cover transition-opacity duration-200 motion-reduce:transition-none",
            state === "loaded" ? "opacity-100" : "opacity-0",
          )}
        />
      ) : (
        <span className="text-muted-foreground absolute inset-0 grid place-items-center">
          <ImageOffIcon aria-hidden="true" className="size-5" />
        </span>
      )}
      <span
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 rounded-[inherit] border border-border/40"
      />
    </span>
  )
}

function Rating({
  value,
  count,
  locale,
  labels,
}: {
  value: number
  count?: number
  locale: string
  labels: ProductCardLabels
}) {
  const pct = Math.max(0, Math.min(100, (value / 5) * 100))
  const stars = (
    <span className="flex gap-px">
      {[0, 1, 2, 3, 4].map((i) => (
        <StarIcon key={i} className="size-3 shrink-0 fill-current [stroke-width:0]" />
      ))}
    </span>
  )
  return (
    <span className="text-xs text-muted-foreground inline-flex items-center gap-1.5 tabular-nums">
      <span aria-hidden="true" className="relative inline-flex">
        <span className="text-slate-300">{stars}</span>
        <span
          className="text-amber-500 absolute inset-y-0 start-0 overflow-hidden"
          style={{ width: `${pct}%` }}
        >
          {stars}
        </span>
      </span>
      <span className="sr-only">{labels.rated}</span>
      <span className="text-foreground font-medium">{value.toFixed(1)}</span>
      {count !== undefined ? (
        <span>
          <span aria-hidden="true">(</span>
          {new Intl.NumberFormat(locale, {
            notation: count >= 10_000 ? "compact" : "standard",
          }).format(count)}
          <span className="sr-only"> {labels.reviews}</span>
          <span aria-hidden="true">)</span>
        </span>
      ) : null}
    </span>
  )
}

const factRow = "flex flex-wrap overflow-hidden gap-x-3"
const fact =
  "relative -ms-3 ps-3 before:absolute before:start-0 before:w-3 before:text-center before:text-muted-foreground before:content-['·']"

function StockLine({
  stock,
  stockCount,
  shipping,
  labels,
}: {
  stock?: ProductStock
  stockCount?: number
  shipping?: string
  labels: ProductCardLabels
}) {
  if (!stock && !shipping) return null
  const status =
    stock === "in-stock" ? (
      <span className="text-emerald-600 font-medium inline-flex items-center gap-1">
        <CheckIcon aria-hidden="true" className="size-3.5" />
        {labels.inStock}
      </span>
    ) : stock === "low-stock" ? (
      <span className="text-amber-600 font-medium inline-flex items-center gap-1">
        <TriangleAlertIcon aria-hidden="true" className="size-3.5" />
        {stockCount !== undefined ? labels.onlyLeft(stockCount) : labels.lowStock}
      </span>
    ) : stock === "out-of-stock" ? (
      <span className="text-destructive font-medium inline-flex items-center gap-1">
        <BanIcon aria-hidden="true" className="size-3.5" />
        {labels.outOfStock}
      </span>
    ) : stock === "preorder" ? (
      <span className="text-primary font-medium inline-flex items-center gap-1">
        <ClockIcon aria-hidden="true" className="size-3.5" />
        {labels.preorder}
      </span>
    ) : null
  return (
    <p className={cn(factRow, "text-xs text-muted-foreground items-center gap-y-1")}>
      {status ? <span className={cn(fact, "inline-flex")}>{status}</span> : null}
      {shipping ? (
        <span className={cn(fact, "inline-flex min-w-0 items-center gap-1")}>
          {status ? null : <TruckIcon aria-hidden="true" className="size-3.5" />}
          {shipping}
        </span>
      ) : null}
    </p>
  )
}

function Price({
  price,
  salePrice,
  money,
  large,
  labels,
}: {
  price: number
  salePrice?: number
  money: Intl.NumberFormat
  large?: boolean
  labels: ProductCardLabels
}) {
  const onSale = salePrice !== undefined && salePrice < price
  const off = onSale ? Math.round((1 - salePrice / price) * 100) : 0
  return (
    <span className="flex flex-wrap items-baseline gap-x-1.5 tabular-nums">
      <span
        className={cn(
          "text-foreground font-semibold",
          large ? "text-lg leading-6" : "text-base leading-6",
        )}
      >
        {onSale ? <span className="sr-only">{labels.salePrice} </span> : null}
        {money.format(onSale ? salePrice : price)}
      </span>
      {onSale ? (
        <>
          <span className="text-xs text-muted-foreground line-through">
            <span className="sr-only">{labels.regularPrice} </span>
            {money.format(price)}
          </span>
          <span className="text-xs font-medium text-emerald-600">{labels.percentOff(off)}</span>
        </>
      ) : null}
    </span>
  )
}

function CompareBox({
  checked,
  onChange,
  overlay,
  label,
}: {
  checked: boolean
  onChange: (checked: boolean) => void
  overlay?: boolean
  label: string
}) {
  return (
    <label
      className={cn(
        "text-xs relative inline-flex h-7 cursor-pointer items-center gap-1.5 select-none",
        overlay
          ? "bg-card text-card-foreground rounded-md border border-border shadow-sm px-2"
          : "text-muted-foreground hover:text-foreground transition-colors duration-150",
        "has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-ring",
      )}
    >
      <input
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="peer sr-only"
      />
      <span
        aria-hidden="true"
        className={cn(
          "rounded-sm grid size-3.5 place-items-center border border-slate-400 bg-card",
          "transition-colors duration-150",
          "peer-checked:bg-primary peer-checked:text-primary-foreground peer-checked:border-primary",
          "[&_svg]:opacity-0 peer-checked:[&_svg]:opacity-100",
        )}
      >
        <CheckIcon className="size-3 [stroke-width:2.5]" />
      </span>
      {label}
    </label>
  )
}

export function ProductCard({
  title,
  description,
  merchant,
  href,
  image,
  imageAlt,
  badge,
  price,
  salePrice,
  currency = "INR",
  locale = "en-IN",
  rating,
  reviewCount,
  variants,
  selection: selectionProp,
  defaultSelection,
  onSelectionChange,
  stock,
  stockCount,
  shipping,
  onAddToCart,
  cartState: cartProp,
  comparable,
  compared: comparedProp,
  defaultCompared = false,
  onComparedChange,
  layout = "grid",
  loading = false,
  error,
  onRetry,
  empty,
  footerSlot,
  labels: labelsProp,
  className,
  ...props
}: ProductCardProps) {
  const labels = { ...DEFAULT_LABELS, ...labelsProp }
  const id = React.useId()
  const groups = (variants ?? []).filter((g) => g?.name && g.options?.length)
  const [selectionState, setSelectionState] = React.useState<Record<string, string>>(() => {
    if (defaultSelection) return defaultSelection
    const initial: Record<string, string> = {}
    for (const g of groups) {
      const open = g.options.filter((o) => o.available !== false)
      if (open.length === 1 && open[0]) initial[g.name] = open[0].value
    }
    return initial
  })
  const selection = selectionProp ?? selectionState
  const [cartState, setCartState] = React.useState<ProductCartState>("idle")
  const [cartError, setCartError] = React.useState<string | null>(null)
  const cart = cartProp ?? cartState
  const [comparedState, setComparedState] = React.useState(defaultCompared)
  const compared = comparedProp ?? comparedState
  const showCompare = comparable ?? (comparedProp !== undefined || onComparedChange !== undefined)
  const list = layout === "list"

  const money = React.useMemo(() => {
    try {
      return new Intl.NumberFormat(locale, { style: "currency", currency })
    } catch {
      return new Intl.NumberFormat(locale, { minimumFractionDigits: 2, maximumFractionDigits: 2 })
    }
  }, [locale, currency])

  const select = (group: string, value: string) => {
    const next = { ...selection, [group]: value }
    setSelectionState(next)
    onSelectionChange?.(next)
    if (cart === "added") setCartState("idle")
  }

  const missing = groups.find((g) => !selection[g.name])
  const soldOut = stock === "out-of-stock"

  const add = async () => {
    if (missing || soldOut || cart === "adding") return
    setCartError(null)
    const result = onAddToCart?.(selection)
    if (!(result instanceof Promise)) {
      setCartState("added")
      return
    }
    setCartState("adding")
    try {
      await result
      setCartState("added")
    } catch {
      setCartState("idle")
      setCartError(labels.cartError)
    }
  }

  if (error) {
    return (
      <div
        data-slot="product-card"
        data-product-state="error"
        role="alert"
        className={cn(surface, "flex-col gap-2 p-4", className)}
        {...props}
      >
        <div className="flex items-center gap-2">
          <CircleAlertIcon aria-hidden="true" className="text-destructive size-4 shrink-0" />
          <span className="font-medium">{labels.unavailable}</span>
        </div>
        <p className="text-xs text-muted-foreground ps-6 text-pretty">{error}</p>
        {onRetry ? (
          <Button size="sm" variant="outline" className="ms-6 self-start" onClick={onRetry}>
            <RotateCcwIcon />
            {labels.retry}
          </Button>
        ) : null}
      </div>
    )
  }

  if (loading) {
    return (
      <div
        data-slot="product-card"
        data-product-state="loading"
        data-layout={layout}
        aria-busy="true"
        className={cn(
          surface,
          list ? "@container items-start gap-3 p-3" : "flex-col overflow-hidden",
          className,
        )}
        {...props}
      >
        <span className="sr-only">Loading product</span>
        <span
          aria-hidden="true"
          className={cn(
            "bg-muted block shrink-0 animate-pulse",
            list
              ? "rounded-lg size-20 @[30rem]:size-24 @[40rem]:size-28"
              : "aspect-[4/3] w-full",
          )}
        />
        <span aria-hidden="true" className={cn("flex flex-1 flex-col gap-2.5 animate-pulse", !list && "p-4")}>
          <span className="bg-muted rounded h-2.5 w-1/4" />
          <span className="bg-muted rounded h-3.5 w-4/5" />
          <span className="bg-muted rounded h-2.5 w-1/3" />
          <span className="bg-muted rounded mt-1 h-4 w-1/4" />
          {list ? null : <span className="bg-muted rounded-lg mt-2 h-8 w-full" />}
        </span>
      </div>
    )
  }

  if (!title) {
    return (
      <div
        data-slot="product-card"
        data-product-state="empty"
        className={cn(surface, "items-start gap-3 p-4", className)}
        {...props}
      >
        <SearchXIcon aria-hidden="true" className="text-muted-foreground mt-0.5 size-4 shrink-0" />
        <div className="flex flex-col gap-0.5">
          <span className="font-medium">{labels.noProduct}</span>
          <span className="text-xs text-muted-foreground text-pretty">
            {empty ?? labels.noMatch}
          </span>
        </div>
      </div>
    )
  }

  const isExternal = href ? !href.startsWith("/") : false
  const titleNode = href ? (
    <a
      href={href}
      target={isExternal ? "_blank" : undefined}
      rel={isExternal ? "noreferrer" : undefined}
      className="rounded-sm underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      {title}
    </a>
  ) : (
    title
  )

  const cartButton = (
    <Button
      size={list ? "sm" : "md"}
      variant={cart === "added" ? "subtle" : missing || soldOut ? "outline" : "solid"}
      disabled={!!missing || soldOut || cart === "adding"}
      onClick={add}
      aria-label={
        cart === "adding" ? labels.addingToCart : cart === "added" ? labels.addAnother : undefined
      }
      className={cn(
        "relative",
        !list && "w-full",
        cart === "adding" && "disabled:opacity-100",
        (missing || soldOut) && "disabled:text-muted-foreground disabled:opacity-100",
      )}
    >
      <span className="grid place-items-center">
        {(["idle", "adding", "added"] as const).map((s) => (
          <span
            key={s}
            aria-hidden={cart !== s}
            className={cn(
              "col-start-1 row-start-1 inline-flex items-center gap-1.5 transition-[opacity,transform] duration-150 motion-reduce:transition-none",
              cart === s ? "scale-100 opacity-100" : "scale-95 opacity-0",
            )}
          >
            {s === "idle" ? (
              <>
                <ShoppingCartIcon />
                {soldOut
                  ? labels.outOfStock
                  : missing
                    ? labels.selectOption(missing.name)
                    : labels.addToCart}
              </>
            ) : s === "adding" ? (
              <>
                <Spinner />
                {labels.adding}
              </>
            ) : (
              <>
                <CheckIcon className="text-emerald-600" />
                {labels.addedToCart}
              </>
            )}
          </span>
        ))}
      </span>
    </Button>
  )

  const variantPickers = groups.length ? (
    <div className={cn("flex flex-col gap-3", list && "flex-row flex-wrap gap-x-5")}>
      {groups.map((g) => (
        <VariantGroup
          key={g.name}
          group={g}
          name={`${id}-${g.name}`}
          value={selection[g.name]}
          onChange={(v) => select(g.name, v)}
          labels={labels}
        />
      ))}
    </div>
  ) : null

  const errorLine = cartError ? (
    <p role="alert" className="text-xs text-destructive flex items-start gap-1.5">
      <CircleAlertIcon aria-hidden="true" className="mt-px size-3.5 shrink-0" />
      {cartError}
    </p>
  ) : null

  const status = (
    <span role="status" className="sr-only">
      {cart === "adding"
        ? labels.addingToCart
        : cart === "added"
          ? labels.addedAnnouncement(title ?? "")
          : ""}
    </span>
  )

  if (list) {
    return (
      <div
        data-slot="product-card"
        data-product-state={cart}
        data-layout="list"
        className={cn(surface, "@container block p-3", className)}
        {...props}
      >
        <div className="grid grid-cols-[auto_minmax(0,1fr)] items-start gap-x-3 gap-y-3 @[30rem]:grid-cols-[auto_minmax(0,1fr)_auto] @[30rem]:gap-x-4">
          <span className="relative shrink-0">
            <ProductImage
              src={image}
              alt={imageAlt}
              className="rounded-lg size-20 @[30rem]:size-24 @[40rem]:size-28"
            />
          </span>
          <div className="flex min-w-0 flex-1 flex-col gap-2 py-0.5">
            <div className="flex min-w-0 flex-col gap-1">
              {merchant || badge ? (
                <span className="text-xs text-muted-foreground truncate">
                  {merchant}
                  {badge ? (
                    <span className="text-primary font-medium">
                      {merchant ? <span aria-hidden="true"> · </span> : null}
                      {badge}
                    </span>
                  ) : null}
                </span>
              ) : null}
              <h3 className="line-clamp-2 font-semibold text-foreground text-pretty">{titleNode}</h3>
              {description ? (
                <p className="text-xs text-muted-foreground line-clamp-2">
                  {description}
                </p>
              ) : null}
              {rating !== undefined ? (
                <Rating value={rating} count={reviewCount} locale={locale} labels={labels} />
              ) : null}
            </div>
            {variantPickers}
            <StockLine stock={stock} stockCount={stockCount} shipping={shipping} labels={labels} />
            {errorLine}
          </div>
          <div className="col-span-2 flex shrink-0 items-center justify-between gap-3 @[30rem]:col-span-1 @[30rem]:h-full @[30rem]:flex-col @[30rem]:items-end @[30rem]:justify-start @[30rem]:gap-2 @[30rem]:py-0.5 @[30rem]:text-end">
            {price !== undefined ? (
              <Price price={price} salePrice={salePrice} money={money} labels={labels} />
            ) : null}
            <div className="flex flex-row-reverse items-center gap-3 @[30rem]:mt-auto @[30rem]:flex-col @[30rem]:items-end @[30rem]:gap-1">
              {onAddToCart || cartProp ? cartButton : null}
              {footerSlot}
              {showCompare ? (
                <CompareBox
                  label={labels.compare}
                  checked={compared}
                  onChange={(next) => {
                    setComparedState(next)
                    onComparedChange?.(next)
                  }}
                />
              ) : null}
            </div>
          </div>
        </div>
        {status}
      </div>
    )
  }

  return (
    <div
      data-slot="product-card"
      data-product-state={cart}
      data-layout="grid"
      className={cn(surface, "flex-col overflow-hidden", className)}
      {...props}
    >
      <span className="relative block">
        <ProductImage src={image} alt={imageAlt} className="aspect-[4/3] w-full" />
        {badge ? (
          <span className="bg-card text-primary border border-border text-xs shadow-sm rounded-md absolute start-2 top-2 inline-flex h-6 items-center px-2 font-medium">
            {badge}
          </span>
        ) : null}
        {showCompare ? (
          <span className="absolute end-2 top-2">
            <CompareBox
              label={labels.compare}
              overlay
              checked={compared}
              onChange={(next) => {
                setComparedState(next)
                onComparedChange?.(next)
              }}
            />
          </span>
        ) : null}
      </span>
      <div className="flex flex-1 flex-col gap-3 p-4">
        <div className="flex min-w-0 flex-col gap-1">
          {merchant ? (
            <span className="text-xs font-mono text-muted-foreground truncate">{merchant}</span>
          ) : null}
          <h3 className="line-clamp-2 font-semibold text-foreground text-pretty">{titleNode}</h3>
          {description ? (
            <p className="text-xs text-muted-foreground line-clamp-2">
              {description}
            </p>
          ) : null}
          {rating !== undefined ? (
            <Rating value={rating} count={reviewCount} locale={locale} labels={labels} />
          ) : null}
        </div>
        {price !== undefined ? (
          <Price price={price} salePrice={salePrice} money={money} large labels={labels} />
        ) : null}
        {variantPickers}
        <StockLine stock={stock} stockCount={stockCount} shipping={shipping} labels={labels} />
        {onAddToCart || cartProp ? <div className="mt-auto pt-1">{cartButton}</div> : null}
        {footerSlot ? <div className={cn(!(onAddToCart || cartProp) && "mt-auto pt-1")}>{footerSlot}</div> : null}
        {errorLine}
      </div>
      {status}
    </div>
  )
}

export default ProductCard
