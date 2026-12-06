/** @odoo-module **/
/*
 * POS Real-Time Stock & Out-of-Stock Control
 *
 * Hardened build: only stable web-framework modules are loaded statically.
 * Point of Sale classes are found at run time by name, the POS service is
 * waited for lazily, and every step is wrapped in try/catch. If anything does
 * not match your Odoo build, the POS still opens normally and a
 * "[my_pos_realtime_stock]" warning is written to the browser console.
 */
import { registry } from "@web/core/registry";
import { patch } from "@web/core/utils/patch";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import * as owl from "@odoo/owl";

// lifecycle hooks are read from the namespace so a missing export never throws
const { onMounted, onPatched, onWillUnmount } = owl;

const TAG = "[my_pos_realtime_stock]";
const round2 = (n) => Math.round(n * 100) / 100;
let POS = null;
let ENV = null;

function findExport(name) {
    const modules = window.odoo?.loader?.modules;
    if (!modules) {
        return null;
    }
    for (const mod of modules.values()) {
        try {
            if (mod && typeof mod === "object" && mod[name]) {
                return mod[name];
            }
        } catch {
            /* ignore */
        }
    }
    return null;
}

function safe(label, fn) {
    try {
        fn();
    } catch (e) {
        console.warn(TAG, label, "skipped:", e);
    }
}

// ------------------------------------------------------------------ helpers
const RT = {
    variantIds(record) {
        if (!record) {
            return [];
        }
        const variants = record.product_variant_ids;
        if (variants && variants.length) {
            return variants.map((v) => v.id ?? v);
        }
        return [record.id];
    },
    isTracked(record) {
        return !!(record && record.is_storable);
    },
    allows(record) {
        return !!(record?.pos_allow_out_of_stock ?? record?.product_tmpl_id?.pos_allow_out_of_stock);
    },
    stock(pos, record) {
        let total = 0;
        let found = false;
        for (const id of RT.variantIds(record)) {
            const qty = pos.rtStock?.[id];
            if (qty !== undefined) {
                total += qty;
                found = true;
            }
        }
        return found ? total : null;
    },
    breakdown(pos, record) {
        const map = {};
        for (const id of RT.variantIds(record)) {
            for (const [label, qty] of pos.rtBreakdown?.[id] || []) {
                map[label] = (map[label] || 0) + qty;
            }
        }
        return Object.entries(map).map(([label, qty]) => ({ label, qty: round2(qty) }));
    },
    cartQty(pos, ids, order = null, exclude = null) {
        order = order || pos.getOrder?.() || pos.get_order?.();
        if (!order) {
            return 0;
        }
        const lines = order.lines || order.get_orderlines?.() || [];
        const excluded = Array.isArray(exclude) ? exclude : [exclude];
        let sum = 0;
        for (const line of lines) {
            const lineKey = line.uuid ?? line.id;
            if (excluded.some((ex) => ex && (ex.uuid ?? ex.id) === lineKey)) {
                continue;
            }
            const pid = line.product_id?.id ?? line.product_id;
            if (ids.includes(pid)) {
                const qty = line.getQuantity ? line.getQuantity() : line.qty;
                if (qty > 0) {
                    sum += qty;
                }
            }
        }
        return sum;
    },
    info(pos, record) {
        if (!RT.isTracked(record)) {
            return null;
        }
        const raw = RT.stock(pos, record);
        if (raw === null) {
            return null;
        }
        const cart = pos.config.pos_deduct_cart_qty ? RT.cartQty(pos, RT.variantIds(record)) : 0;
        const qty = raw - cart;
        const own = record.pos_low_stock_threshold ?? record.product_tmpl_id?.pos_low_stock_threshold;
        const threshold = own > 0 ? own : pos.config.pos_low_stock_threshold;
        const state = qty <= 0 ? "out" : qty <= threshold ? "low" : "ok";
        return {
            raw,
            qty: round2(qty),
            state,
            unlimited: RT.allows(record),
            breakdown: pos.config.pos_show_stock_breakdown ? RT.breakdown(pos, record) : [],
        };
    },
    canAdd(pos, record, qty, order = null, exclude = null) {
        if (!RT.isTracked(record) || RT.allows(record)) {
            return { ok: true };
        }
        const stock = RT.stock(pos, record);
        if (stock === null) {
            return { ok: true };
        }
        const inOrder = RT.cartQty(pos, RT.variantIds(record), order, exclude);
        const maxQty = stock - inOrder;
        if (qty <= maxQty + 1e-9) {
            return { ok: true, maxQty };
        }
        const name = record.display_name || record.name;
        let message;
        if (maxQty <= 0) {
            message =
                inOrder > 0
                    ? _t("All available stock of %(name)s (%(qty)s) is already in the order.", {
                          name,
                          qty: round2(stock),
                      })
                    : _t("%(name)s is out of stock.", { name });
        } else {
            message = _t("Only %(qty)s unit(s) of %(name)s available in stock.", {
                qty: round2(maxQty),
                name,
            });
        }
        return { ok: false, maxQty: Math.max(maxQty, 0), message };
    },
    notify(pos, message) {
        const notification = pos.notification || pos.env?.services?.notification;
        notification?.add(message, { type: "danger" });
    },
    checkOrder(pos, order) {
        const issues = [];
        const lines = order?.lines || order?.get_orderlines?.() || [];
        const seen = new Set();
        for (const line of lines) {
            const record = line.product_id;
            if (!record || seen.has(record.id)) {
                continue;
            }
            seen.add(record.id);
            if (!RT.isTracked(record) || RT.allows(record)) {
                continue;
            }
            const stock = RT.stock(pos, record);
            if (stock === null) {
                continue;
            }
            const wanted = RT.cartQty(pos, [record.id], order);
            if (wanted > stock + 1e-9) {
                issues.push(
                    _t("%(name)s: ordered %(wanted)s, available %(stock)s", {
                        name: record.display_name || record.name,
                        wanted: round2(wanted),
                        stock: round2(Math.max(stock, 0)),
                    })
                );
            }
        }
        return issues;
    },
    async refresh(pos) {
        if (pos._rtLoading) {
            return;
        }
        pos._rtLoading = true;
        try {
            const orm = ENV?.services?.orm || pos.env?.services?.orm;
            const res = await orm.call("product.product", "get_pos_realtime_stock", [pos.config.id]);
            pos.rtStock = res?.qty || {};
            pos.rtBreakdown = res?.breakdown || {};
            pos._rtNameMap = null;
            renderAll();
        } catch (e) {
            console.warn(TAG, "stock refresh failed", e);
        } finally {
            pos._rtLoading = false;
        }
    },
};

// ------------------------------------------------------------- POS store
function patchStore(pos) {
    const proto = Object.getPrototypeOf(pos);
    const overrides = {
        async addLineToOrder(vals, order, ...rest) {
            try {
                if (this.config.pos_block_out_of_stock && vals) {
                    let product = vals.product_id;
                    if (typeof product === "number") {
                        product = this.models["product.product"]?.get(product);
                    }
                    product = product || vals.product_tmpl_id;
                    const qty = vals.qty ?? 1;
                    if (product && qty > 0 && !vals.refunded_orderline_id) {
                        const res = RT.canAdd(this, product, qty, order);
                        if (!res.ok) {
                            RT.notify(this, res.message);
                            return;
                        }
                    }
                }
            } catch (e) {
                console.warn(TAG, "stock check failed", e);
            }
            const line = await super.addLineToOrder(vals, order, ...rest);
            scheduleRender();
            return line;
        },
    };
    if (typeof proto.addLineToOrder !== "function") {
        console.warn(TAG, "addLineToOrder not found: out-of-stock blocking on add is disabled");
        delete overrides.addLineToOrder;
    }
    if (Object.keys(overrides).length) {
        patch(proto, overrides);
    }
    if (typeof proto.syncAllOrders === "function") {
        patch(proto, {
            async syncAllOrders() {
                const result = await super.syncAllOrders(...arguments);
                RT.refresh(this);
                return result;
            },
        });
    }
    if (Object.getOwnPropertyDescriptor(proto, "productsToDisplay")?.get) {
        patch(proto, {
            get productsToDisplay() {
                return filterHidden(this, super.productsToDisplay);
            },
        });
    }
}

function filterHidden(pos, list) {
    if (!Array.isArray(list) || !pos?.config?.pos_hide_out_of_stock) {
        return list;
    }
    return list.filter((product) => {
        const info = RT.info(pos, product);
        return !info || info.unlimited || info.raw > 0;
    });
}

// ------------------------------------------------------- product card badge
const CARDS = new Set();
let renderQueued = false;

function renderAll() {
    for (const entry of CARDS) {
        renderBadge(entry.comp, entry.pos);
    }
}

function scheduleRender() {
    if (renderQueued) {
        return;
    }
    renderQueued = true;
    setTimeout(() => {
        renderQueued = false;
        renderAll();
    }, 0);
}

function nameMap(pos) {
    if (!pos._rtNameMap) {
        const map = new Map();
        for (const model of ["product.template", "product.product"]) {
            const records = pos.models?.[model]?.getAll?.() || [];
            for (const r of records) {
                const key = (r.display_name || r.name || "").trim();
                if (key && !map.has(key)) {
                    map.set(key, r);
                }
            }
        }
        pos._rtNameMap = map;
    }
    return pos._rtNameMap;
}

function cardRecord(pos, comp) {
    const props = comp.props || {};
    const name = (props.name || "").trim();
    const candidates = [
        props.product,
        pos.models?.["product.product"]?.get?.(props.productId),
        pos.models?.["product.template"]?.get?.(props.productId),
    ];
    // accept a candidate only when its name matches the card (avoids id clashes)
    let record = candidates.find(
        (r) => r && ((r.display_name || "").trim() === name || (r.name || "").trim() === name)
    );
    if (!record && name) {
        record = nameMap(pos).get(name);
    }
    if (!record && !pos._rtWarned) {
        pos._rtWarned = true;
        console.warn(TAG, "no product matched for a card", Object.keys(props), name);
    }
    return record || null;
}

function cardRoot(comp) {
    const bdom = comp.__owl__?.bdom;
    const el = bdom?.firstNode?.() ?? bdom?.el ?? comp.el;
    return el instanceof HTMLElement ? el : null;
}

function installClickGuard(root, comp, pos) {
    // Capture-phase guard: stops the click BEFORE the card adds the product,
    // whatever the POS method names are in this Odoo version.
    if (root._rtGuard) {
        return;
    }
    root._rtGuard = true;
    root.addEventListener(
        "click",
        (ev) => {
            try {
                if (!pos.config.pos_block_out_of_stock) {
                    return;
                }
                const record = cardRecord(pos, comp);
                if (!record) {
                    return;
                }
                const res = RT.canAdd(pos, record, 1);
                if (!res.ok) {
                    ev.stopImmediatePropagation();
                    ev.preventDefault();
                    RT.notify(pos, res.message);
                }
            } catch (e) {
                console.warn(TAG, "click guard failed", e);
            }
        },
        true
    );
}

function renderBadge(comp, pos) {
    try {
        const root = cardRoot(comp);
        if (!root) {
            return;
        }
        const cfg = pos.config;
        const record = cardRecord(pos, comp);
        const info = RT.info(pos, record);
        let badge = root.querySelector(":scope > .rt-stock-badge");
        let overlay = root.querySelector(":scope > .rt-stock-overlay");

        if (record) {
            installClickGuard(root, comp, pos);
        }

        // hide products without stock from the grid
        const hide = !!(cfg.pos_hide_out_of_stock && info && !info.unlimited && info.raw <= 0);
        root.classList.toggle("rt-stock-hidden", hide);

        if (!info || !cfg.pos_show_stock) {
            badge?.remove();
            overlay?.remove();
            return;
        }
        if (getComputedStyle(root).position === "static") {
            root.style.position = "relative";
        }
        if (!badge) {
            badge = document.createElement("span");
            root.appendChild(badge);
        }
        const label =
            info.state === "out"
                ? _t("Out of stock")
                : info.state === "low"
                ? _t("Low: %s", info.qty)
                : _t("Stock: %s", info.qty);
        badge.className = `rt-stock-badge rt-stock-${info.state}`;
        badge.textContent = String(label);
        badge.title = info.breakdown.length
            ? [String(_t("Stock by warehouse / location"))]
                  .concat(info.breakdown.map((b) => `${b.label}: ${b.qty}`))
                  .join("\n")
            : "";
        const blocked = info.state === "out" && !info.unlimited && cfg.pos_block_out_of_stock;
        if (blocked && !overlay) {
            overlay = document.createElement("div");
            overlay.className = "rt-stock-overlay";
            root.appendChild(overlay);
        } else if (!blocked && overlay) {
            overlay.remove();
        }
    } catch (e) {
        console.warn(TAG, "badge render failed", e);
    }
}

function patchCard() {
    const ProductCard = findExport("ProductCard");
    if (!ProductCard) {
        console.warn(TAG, "ProductCard not found: stock badge disabled");
        return;
    }
    patch(ProductCard.prototype, {
        setup() {
            super.setup(...arguments);
            try {
                const pos = useService("pos");
                const entry = { comp: this, pos };
                onMounted(() => {
                    CARDS.add(entry);
                    renderBadge(this, pos);
                });
                onPatched(() => renderBadge(this, pos));
                onWillUnmount(() => CARDS.delete(entry));
            } catch (e) {
                console.warn(TAG, "product card hook failed", e);
            }
        },
    });
}

// ----------------------------------------------------- order line / screens
function patchLine() {
    const PosOrderline = findExport("PosOrderline");
    if (!PosOrderline || typeof PosOrderline.prototype.setQuantity !== "function") {
        console.warn(TAG, "PosOrderline.setQuantity not found: quantity-change blocking disabled");
        return;
    }
    patch(PosOrderline.prototype, {
        setQuantity(quantity, keep_price) {
            try {
                const pos = POS;
                if (pos?.config?.pos_block_out_of_stock) {
                    const wanted = parseFloat(quantity);
                    const current = this.getQuantity ? this.getQuantity() : this.qty;
                    const product = this.product_id || this.getProduct?.();
                    if (!isNaN(wanted) && wanted > 0 && wanted > current && product && !this.refunded_orderline_id) {
                        // while merging a freshly added line into this one, that new line is
                        // already part of `wanted`, so it must not be counted twice
                        const res = RT.canAdd(pos, product, wanted, this.order_id, [this, this._rtMergeFrom]);
                        if (!res.ok) {
                            RT.notify(pos, res.message);
                            quantity = Math.max(res.maxQty, current);
                        }
                    }
                }
            } catch (e) {
                console.warn(TAG, "quantity check failed", e);
            }
            const result = super.setQuantity(quantity, keep_price);
            scheduleRender();
            return result;
        },
    });
    if (typeof PosOrderline.prototype.merge === "function") {
        patch(PosOrderline.prototype, {
            merge(orderline) {
                this._rtMergeFrom = orderline;
                try {
                    return super.merge(...arguments);
                } finally {
                    this._rtMergeFrom = null;
                }
            },
        });
    }
}

function patchScreens() {
    const ProductScreen = findExport("ProductScreen");
    if (ProductScreen && Object.getOwnPropertyDescriptor(ProductScreen.prototype, "productsToDisplay")?.get) {
        patch(ProductScreen.prototype, {
            get productsToDisplay() {
                return filterHidden(this.pos, super.productsToDisplay);
            },
        });
    }
    const PaymentScreen = findExport("PaymentScreen");
    if (PaymentScreen && typeof PaymentScreen.prototype.validateOrder === "function") {
        patch(PaymentScreen.prototype, {
            async validateOrder(isForceValidate) {
                try {
                    const pos = this.pos;
                    if (pos?.config?.pos_block_out_of_stock && pos.config.pos_recheck_on_validate) {
                        await RT.refresh(pos);
                        const issues = RT.checkOrder(pos, this.currentOrder);
                        if (issues.length) {
                            const AlertDialog = findExport("AlertDialog");
                            if (AlertDialog && this.env.services.dialog) {
                                this.env.services.dialog.add(AlertDialog, {
                                    title: _t("Insufficient Stock"),
                                    body: issues.join("\n"),
                                });
                            } else {
                                RT.notify(pos, issues.join(" | "));
                            }
                            return;
                        }
                    }
                } catch (e) {
                    console.warn(TAG, "validation stock check failed", e);
                }
                return super.validateOrder(...arguments);
            },
        });
    }
}

// ------------------------------------------------------------------- start
function init(pos) {
    POS = pos;
    pos.rtStock = {};
    pos.rtBreakdown = {};
    const cfg = pos.config;
    if (!cfg || cfg.pos_show_stock === undefined) {
        console.warn(TAG, "POS config fields not loaded - upgrade the module (-u my_pos_realtime_stock).");
        return;
    }
    safe("store", () => patchStore(pos));
    RT.refresh(pos);
    setInterval(renderAll, 1500); // keeps badges in step with the current order
    const sec = cfg.pos_stock_refresh_interval;
    if (sec > 0) {
        setInterval(() => RT.refresh(pos), Math.max(sec, 5) * 1000);
    }
    document.addEventListener("visibilitychange", () => {
        if (!document.hidden) {
            RT.refresh(pos);
        }
    });
}

function waitForPos(env, tries = 0) {
    const pos = env.services.pos;
    if (pos) {
        safe("init", () => init(pos));
        return;
    }
    if (tries < 600) {
        setTimeout(() => waitForPos(env, tries + 1), 100);
    }
}

registry.category("services").add("rt_pos_stock", {
    // no hard dependency on the "pos" service: it is picked up lazily
    start(env) {
        ENV = env;
        safe("card", patchCard);
        safe("line", patchLine);
        safe("screens", patchScreens);
        waitForPos(env);
    },
});
