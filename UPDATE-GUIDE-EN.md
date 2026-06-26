# 🔄 How to Update the Trainer When the Game Updates (Detailed Guide)

Every time the game (Task Bar Hero) updates, its `GameAssembly.dll` and
`global-metadata.dat` change. As a result, the **RVA addresses** and **field offsets**
the trainer uses shift → the trainer stops working or behaves incorrectly.

Good news: you **don't need to search for the addresses by hand**. The
`tools/resolve_offsets.py` script **automatically finds** the addresses from a new dump
and updates `src/agent.js`. You only ask an AI for help in the rare cases where the script
says "ELLE BAK" (look manually) — a ready-made prompt is provided below.

---

## 📋 SUMMARY (if you're experienced)

```
1) Generate new dump.cs   -> with Il2CppDumper (GameAssembly.dll + global-metadata.dat)
2) Place dump.cs          -> dUMPER\dump.cs
3) Resolve addresses      -> python\python.exe tools\resolve_offsets.py
4) Write                  -> python\python.exe tools\resolve_offsets.py --write
5) If any "ELLE BAK"      -> ask an AI (prompt below)
6) Rebuild                -> build_panel.bat
7) Test                   -> open the game, run the exe
```

Details below ⬇️

---

## STEP 1 — Download Il2CppDumper

1. Go to: **https://github.com/Perfare/Il2CppDumper/releases**
2. In the latest release, download **`Il2CppDumper-net8-x64-vX.X.X.zip`** (or `win-x64`).
3. Extract it into a folder (e.g. `C:\Il2CppDumper`).
4. You may need the **.NET 8 Desktop Runtime** — if it doesn't run, install "Desktop
   Runtime x64" from https://dotnet.microsoft.com/download/dotnet/8.0

> Note: if you download the "self-contained" build, you won't need to install .NET — it runs directly.

---

## STEP 2 — Find the game files

Il2CppDumper needs two files:

| File | Where |
|---|---|
| `GameAssembly.dll` | In the game's main folder |
| `global-metadata.dat` | `<game>\<Game>_Data\il2cpp_data\Metadata\global-metadata.dat` |

**Finding the game folder (Steam):**
Steam → Library → right-click the game → **Manage → Browse local files**.
The opened folder contains `GameAssembly.dll`. Inside `..._Data\il2cpp_data\Metadata\`
you'll find `global-metadata.dat`.

---

## STEP 3 — Generate dump.cs

1. Run `Il2CppDumper.exe`.
2. It asks in order (or use drag & drop):
   - First select **`GameAssembly.dll`**
   - Then select **`global-metadata.dat`**
   - If it asks for an output folder, pick one (e.g. `dump-output` on your desktop)
3. When done, the output folder contains:
   `dump.cs`, `il2cpp.h`, `script.json`, `stringliteral.json`, ...
4. We only need **`dump.cs`**.

**Easiest way:** drag & drop both `GameAssembly.dll` and `global-metadata.dat` onto
`Il2CppDumper.exe` at once → the dumps are generated automatically.

---

## STEP 4 — Put dump.cs in place

In the trainer folder, create a folder named **`dUMPER`** (if it doesn't exist) and copy
the new `dump.cs` into it:

```
TBH-Trainer-paylas\
 └─ dUMPER\
     └─ dump.cs   <-- new dump goes here
```

> By default `resolve_offsets.py` looks at `dUMPER\dump.cs`. If it's elsewhere:
> `... tools\resolve_offsets.py --dump "C:\path\dump.cs"`

---

## STEP 5 — Resolve addresses AUTOMATICALLY

Open **cmd** in the trainer folder (type `cmd` in the address bar and press Enter), then run:

```
python\python.exe tools\resolve_offsets.py
```

This prints a table. Each row is one target:

```
TARGET              NEW RVA       AGENT/OLD     STATUS
----------------------------------------------------------
edg_shared          0xBFE930      0xBFE930      ayni (same)
monster_gpx         0xC09120      0xC05780      DEGISTI/yeni (changed/new)   <- address shifted (normal)
spawn_3             -             0x909AB0      !! eslesme yok -> ELLE BAK   <- needs AI
```

- **ayni / DEGISTI/yeni** (same / changed) → the script handles it, no problem.
- **`!! ... ELLE BAK`** (look manually) → the script couldn't find it; you'll ask an AI in STEP 7.

Below the table there's also a **field offset** check:
```
FIELD                     DUMP      STATUS
Monster.MonsterType       0x3C0     JS'te var (ok) (present in JS)
DamageInfo.OriginDamage   0x10      !! YOK: agent.js -> offset shifted, fix manually
```
The "YOK" (missing) ones are fixed with AI too (STEP 7).

---

## STEP 6 — WRITE what it found

If the table is mostly clean (only "same/changed"), write the changes:

```
python\python.exe tools\resolve_offsets.py --write
```

This automatically updates the RVA table in `src\agent.js`.

> ⚠️ If any target shows "ELLE BAK", the script **refuses to write**. First do STEP 7,
> fix agent.js manually/with AI, then run `--write` again (or, if you already wrote the
> remaining ones with AI, go straight to STEP 8).
>
> ⚠️ **Field offsets are NOT written automatically** — you always fix those manually/with
> AI in the `OFF = { ... }` table inside `src\agent.js`.

---

## STEP 7 — For "ELLE BAK" items, ASK AN AI

If the script couldn't find a target (name/signature changed too much) or a field offset
shifted, **don't bother searching** — ask ChatGPT / Claude / Gemini. Use the ready-made prompt below.

### 🤖 Ready-made prompt (copy-paste)

> Below is a section from the `dump.cs` of a Unity IL2CPP game and the address table from
> my Frida trainer's `agent.js`. The game updated and I can't find the RVA address (or
> field offset) of one target. Method/field **names change with every update**, so match by
> **signature + class hierarchy**, NOT by name.
>
> **What I need to find:** `<paste the TARGET NAME and the description the script printed,
> e.g.: spawn_3 = "uz.uc AddItemResult(int,ulong,int=1,bool=False) [match 2]">`
>
> **Relevant dump.cs section:**
> ```
> <paste the ENTIRE relevant class from dump.cs here>
> ```
>
> **Current agent.js table:**
> ```
> <paste the RVA = {...} or OFF = {...} table from agent.js here>
> ```
>
> Tell me clearly: which line (`xxx: 0x...`) should I replace with which new value?
> Answer only in the format "this line → this new value".

### How do I find the relevant section in dump.cs?

- Open `dump.cs` with Notepad / VS Code.
- Use **Ctrl+F** to search for the fixed part of the signature. Examples (names change, signature is stable):
  - Item spawn → search `AddItemResult`
  - Damage → search `DamageInfo a, bool b`
  - Speed → search `set_timeScale`
  - Field offset → search the class name (e.g. `class Monster : Unit`), look at the
    `// 0x...` offsets below it.
- Copy the whole block of that class (between `{` and `}`) and paste it into the prompt.

The AI tells you "this line → this value"; you then open `src\agent.js` and change that line manually.

---

## STEP 8 — Rebuild

After all addresses are updated:

```
build_panel.bat   (double-click)
```

`dist\TBH-Trainer.exe` is rebuilt.

---

## STEP 9 — Test

1. Open the game and reach the **main screen** (where you can enter combat).
2. Run `dist\TBH-Trainer.exe`.
3. If the panel shows "Attached: ... (PID ...)", it connected successfully.
4. Try God Mode / speed / item spawn. If they work, the update is done ✅
5. If a single feature doesn't work → its RVA is still wrong; repeat STEPS 5–7 for that target.

---

## 🆕 BONUS — Updating the item list (if new items were added)

If the game added new items, refresh the item catalog:

```
python\python.exe tools\fetch_items.py
```

This updates `data\items.json` (pulls from the item source). Then run `build_panel.bat` again.

---

## 📌 Important notes

- **Don't trust names:** names like `edg`, `gpx`, `kno`, `wm`, `va.ud` change with every
  update. That's why we always match by signature + class structure (both the script and the AI do this).
- **Field offsets can shift** but rarely. If the script doesn't say "YOK" (missing), you don't need to touch them.
- **Multiple candidates (match 0/1/2/3):** some targets have several functions with the same
  signature (e.g. 4 candidates for item spawn). All are captured; the trainer tries them all.
  If the candidate count drops (e.g. 4 → 2), the script says "eslesme yok" (no match); in that
  case, instead of deleting that line in `agent.js`, you can point it to the closest existing
  candidate (best to ask the AI).
- If something breaks: note which feature doesn't work, and only check that target's RVA.
- `dUMPER\dump.cs` is very large (can be hundreds of MB) — this is normal, it's just a reference.

---

**In short:** in 90% of cases just 3 commands are enough:
`resolve_offsets.py` → `resolve_offsets.py --write` → `build_panel.bat`.
For the remaining 10%, use the AI prompt above.
