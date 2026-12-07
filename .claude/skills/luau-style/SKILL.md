---
name: luau-style
description: "Luau coding rules for this repo - strict typing, naming, module shape, the task library, Trove cleanup, and the Luau traps that catch JavaScript/TypeScript developers (1-based arrays, ~=, nil holes, # on dictionaries, : vs ., .. concatenation). Use whenever you write, review or fix any .luau file, hit a luau-lsp type error, or translate a JS/TS idea into Luau."
---

# Luau style

Sources: Roblox Lua Style Guide (roblox.github.io/lua-style-guide), Luau type docs (luau.org/types).
StyLua decides formatting; do not argue with it. Selene and luau-lsp must pass.

## File shape

Every file, in this order:

```lua
--!strict
-- One or two lines on why this module exists (not what file it is).

local Players = game:GetService("Players")              -- 1. services
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Trove = require(ReplicatedStorage.Packages.Trove) -- 2. packages, then project modules
local Shop = require(ReplicatedStorage.Shared.Shop)

local MAX_ITEMS = 50                                     -- 3. constants

local Inventory = {}                                     -- 4. the exported table

function Inventory.count(items: { string }): number
	return #items
end

return Inventory                                         -- 5. one return
```

- Always `game:GetService("X")`, never `game.X`.
- Requires are instance paths, at the top of the file, never inside functions.
- The file name matches what it returns: `ShopService.luau` returns `ShopService`.

## Naming

| Kind | Style | Example |
|---|---|---|
| modules, types, classes, Roblox APIs | PascalCase | `ShopService`, `type ItemId` |
| locals, functions, fields | camelCase | `coinCount`, `getPrice` |
| module-level constants | LOUD_SNAKE_CASE | `MAX_ITEMS` |
| private fields | leading underscore | `self._trove` |

Acronyms are not all caps: `getHttpUrl`, not `getHTTPURL`. Spell words out.

## Types

- `--!strict` on every file. Annotate function parameters and returns; let locals infer.
- Export shared shapes from the module that owns them: `export type Item = { id: string, price: number }`.
- Optional: `number?`. Unions of literals model states: `type Phase = "Lobby" | "Playing" | "Ended"`.
- Arrays `{ T }`, maps `{ [K]: V }`.
- Narrow with `typeof(x) == "number"` or `if x then`; use `x:IsA("BasePart")` for instances.
- A `::` cast is a type-checker assertion; nothing checks it at runtime. Use it for `WaitForChild`
  results (`folder:WaitForChild("Coins") :: IntValue`) and dynamic requires. Never cast a
  remote argument instead of validating it. A `t` check does not narrow the type, so after
  the check, cast once to the type it proved (see `remote-security`). Elsewhere narrow
  instead of casting: `typeof(x) == "string"`, `if x then`, `assert(x)`.
- `any` turns off checking. Prefer `unknown` and narrow it.
- Instance types are strict here (`strictDatamodelTypes`). If an instance from the tree is
  wrongly rejected where its class is expected, annotate the local with that class
  (`local event: RemoteEvent = ...`) instead of casting through `any`.
- Freeze constant tables: `return table.freeze(Config)`.

## Methods: `:` vs `.`

`obj:method(a)` is sugar for `obj.method(obj, a)`. Define and call consistently.

```lua
function Counter:increment()   -- self is implicit
	self.value += 1
end
counter:increment()            -- correct
counter.increment()            -- bug: self is nil
```

Module-level helpers that do not need state use `.`: `Shop.checkPurchase(coins, inventory, item)`.

## task library and threads

| Do | Never |
|---|---|
| `task.wait(1)` | `wait(1)` |
| `task.spawn(fn, ...)` (run now, in a new thread) | `spawn(fn)` |
| `task.defer(fn, ...)` (run at end of this resumption cycle) | |
| `task.delay(2, fn)` | `delay(2, fn)` |
| `task.cancel(thread)` | |

A function that yields ends in `Async` by convention (`loadProfileAsync`). Callers then know it can wait.

## Cleanup with Trove

Anything with a lifetime goes in a Trove owned by that lifetime.

```lua
local trove = Trove.new()
trove:Connect(player:GetAttributeChangedSignal("Coins"), onCoinsChanged)
trove:Add(task.spawn(loop))     -- threads are cancelled on clean
trove:Add(part)                 -- instances are destroyed on clean
-- later, when the owner goes away:
trove:Clean()
```

Per-player state: create a Trove on `Players.PlayerAdded`, clean it on `Players.PlayerRemoving`.

## Traps for JavaScript developers

| JS | Luau | Note |
|---|---|---|
| `arr[0]` | `arr[1]` | arrays start at 1 |
| `!==` | `~=` | `!=` is a syntax error |
| `&&`, `\|\|`, `!` | `and`, `or`, `not` | |
| `"a" + b` | `"a" .. b` or `` `a{b}` `` | `+` on strings coerces or errors |
| `null`, `undefined` | `nil` | one empty value |
| `0`, `""` are falsy | only `nil` and `false` are falsy | `if count then` is true for 0 |
| `arr.length` | `#arr` | only for arrays with no gaps |
| `Object.keys(o).length` | count with a loop | `#dict` is 0 |
| `arr.push(x)` | `table.insert(arr, x)` | |
| `for (const x of arr)` | `for i, x in arr do` | generalized iteration; no `ipairs` needed |
| `x ?? y` | `if x == nil then y else x` | `x or y` replaces `false` too |
| `let` | `local` | a missing `local` creates a global; selene flags it |
| `try/catch` | `pcall(fn, ...)` returns `ok, resultOrError` | |
| `a ? b : c` | `if a then b else c` | if-expression |

- Setting an array element to `nil` makes a hole; `#` is then unreliable. Use `table.remove`.
- Numbers are doubles. `0/0` is NaN and `NaN ~= NaN`. `1/0` is `math.huge`.
- Integer division is `//`. String indexes start at 1: `string.sub(s, 1, 3)`.
- Tables are passed by reference. Copy with `table.clone(t)` (shallow).

## Checklist

- [ ] `--!strict` first line; services, requires, constants, module, return in order
- [ ] Parameters and returns annotated; no unexplained `any` or `::` cast
- [ ] Only `task.*`; yielding functions named `...Async`; nothing yields in `Init`
- [ ] Every `:Connect` stored in a Trove that is cleaned
- [ ] No `#` on dictionaries, no `nil` holes in arrays, no 0-based indexing
- [ ] `stylua`, `selene`, `luau-lsp analyze` clean (sourcemap regenerated if files moved)
