# CounterTalk: Hackathon Pitch Script

**Total time:** about 5 minutes (3 min talk + 2 min live demo), then Q&A
**Format:** each section has **[SLIDE]** (what goes on screen), **SAY** (what you speak) and **DO** (demo actions).

---

## 0. Before you go on stage (checklist)

- [ ] Backend running: `cd backend && uvicorn app.main:app --reload` (port 8010)
- [ ] Frontend running: `cd frontend && npm run dev` (port 5180), open in **Chrome or Edge**
- [ ] Logged in, a **new empty sales bill** open, microphone permission already allowed
- [ ] **Conversation mode on** (button under the mic) so the whole bill is one spoken conversation, hands off the keyboard
- [ ] Dashboard shows the **Voice billing** tiles (time per bill, % understood). Make 3 or 4 practice bills first so the numbers are real
- [ ] Laptop volume up so the judges hear the spoken replies
- [ ] Backup plan: if the hall is noisy or the mic fails, **type the same commands** in the box under the mic. It uses the same pipeline, so say: *"Same engine, just typed."*
- [ ] WhatsApp demo (optional): phone ready with the business number chat open
- [ ] Dashboard tab loaded with some saved bills so the numbers aren't zero

---

## 1. Hook (0:00 to 0:30)

**[SLIDE]** A photo or sketch of a busy kirana / agri-input shop counter. Text: *"₹270 × 2 + 5% GST... wait, which Urea?"*

**SAY:**
> "Picture a fertilizer shop in a village near Pune at 10 a.m. There are eight farmers at the counter. The owner is typing a GST bill on a computer with one finger: customer name, product, quantity, rate, GST, discount. One bill takes three to four minutes, the queue grows, and a typo in the rate or the GST becomes a loss or a tax problem later.
>
> India has more than 6 crore small businesses. Most of their owners talk all day in Hindi, Marathi or a mix of both, but billing software expects them to type English into forms."

---

## 2. Problem (0:30 to 1:00)

**[SLIDE]** Three pain points with icons:
1. Slow: 3 to 4 minutes per bill, long queues
2. Error-prone: wrong rate, wrong GST, wrong product variant
3. Built for accountants, not shopkeepers: English-only forms

**SAY:**
> "Billing software today is slow, easy to get wrong, and built for accountants. Shop staff aren't accountants, and they don't think in English forms. They think in sentences like *'Rahul ke liye do bag Urea, 270 rupaye.'*
>
> So we asked: what if the bill could just listen?"

---

## 3. Solution (1:00 to 1:30)

**[SLIDE]** Logo **CounterTalk**. Tagline: *"Bolo, bill bano."* (Speak, and the bill is made.)
Under it: Hindi · Marathi · English · Hinglish · Devanagari

**SAY:**
> "CounterTalk is voice-first billing for Indian businesses. You speak the way you normally talk, in Hindi, Marathi, English or a mix, and CounterTalk builds a proper GST sales or purchase bill live on the screen.
>
> It checks every customer and product against your own catalog. If something is unclear it asks a short question, and it **never saves anything until you say Yes, Haan or Ho.**
>
> Let me show you."

---

## 4. Live demo (1:30 to 3:30)

**[SCREEN]** Switch to the app: CounterTalk with an empty sales bill.

### Step 1: Pick the customer
**DO:** Turn on **Conversation mode** (or press Space) and say: **"Rahul ke liye sales bill banao"**. From here on, don't touch the laptop: the mic reopens by itself after every reply.
**SAY (while it updates):**
> "It picked the customer Rahul Patil from the catalog and replied out loud in the language I used."

### Step 2: Add an item, and see how it handles ambiguity
**DO:** Say: **"Nexa don nag, 200 rupaye each, 18% GST"**
**SAY:**
> "I said *don*, which is Marathi for two, and *nag*, meaning pieces. But we have two Nexa products, so instead of guessing it asks: *Nexa 5kg or Nexa 10kg?*"

**DO:** Say: **"pehla"** (or "1")
> "I said *pehla*, the first one, and now the line is added: 2 pieces at ₹200, GST 18%. The line that changed flashes green."

### Step 3: Several things in one sentence
**DO:** Say: **"Nexa ka daha takke discount do, freight pachaas rupaye"**
**SAY:**
> "That was one sentence with two actions: a 10% discount (*daha takke* is Marathi) and ₹50 freight. The totals, GST and grand total update immediately."

### Step 4: Fix a mistake
**DO:** Say: **"Undo last"** (or **"Quantity 12 karo"**)
**SAY:**
> "Mistakes happen at a busy counter, so every command can be undone, by voice."

> If it talks too long, just tap the mic (or press Space) and speak: it stops and listens. That's barge-in, like talking to a person.

### Step 5: Save safely
**DO:** Say: **"Save"**, wait for the summary, then say **"Haan"**. Then say **"Bas"** to end the conversation.
**SAY:**
> "Before saving it reads the summary back. Only after a clear *Haan* does it save, give a proper bill number like **SB/26-27/0001**, and reduce stock, picking the batch that expires first."

### Step 6 (optional, if time): Ask the business a question
**DO:** Open the Dashboard and ask: **"Who owes me the most?"** or **"Aaj ki sales kitni?"**
**SAY:**
> "The owner can also ask questions about the business in plain language: today's sales, who owes money, how much stock is left."

### Step 7: WhatsApp, the agent in your pocket
**DO:** On the phone, send a **voice note**: *"Rahul ke liye Urea 2 bag 270 rupaye"*, then voice notes *"save"* and *"haan"*.
**SAY:**
> "Every shopkeeper already uses WhatsApp, so the same agent lives there too. I speak a voice note and it answers with a voice note."

**DO:** Show the **PDF bill** that arrives in the chat, then send: *"Rahul ko payment reminder bhejo"*.
> "Once it's saved, the PDF bill arrives, ready to forward to the customer. And collecting udhaar is one sentence: it works out what Rahul owes and hands me a ready-to-send reminder."

---

## 5. How it works (3:30 to 4:10)

**[SLIDE]** Pipeline diagram:

```
 Mic / WhatsApp voice note
        │
        ▼
 Normalizer ── Devanagari → Latin, "don she" → 200, spelling variants
        │
        ▼
 Rule parser ── fast and free, handles common commands, many actions per sentence
        │ (only if unclear)
        ▼
 LLM (Azure OpenAI) ── returns ONLY validated JSON actions from a fixed schema
        │
        ▼
 Matching ── fuzzy + phonetic (Vanita / Wanita / Banita → Vanita)
        │
        ▼
 Executor ── updates bill, GST split, FEFO stock, undo snapshot, reply in your language
```

**SAY:**
> "Under the hood: speech goes through a normalizer that understands Devanagari and Indian number words, like *don she* for two hundred or *dedh* for one and a half.
>
> A rule-based parser handles most commands instantly and at no cost. Only when a sentence is complex do we call an LLM, and even then the LLM can't touch the bill directly. It can only return structured JSON actions, which we validate and run through the same executor. **The AI suggests and the rules decide.**
>
> Phonetic matching handles accents, so Vanita, Wanita and Banita all find the same customer."

**Tech line (one sentence):**
> "FastAPI and Postgres on Neon at the back, React with Tailwind and shadcn at the front, Docker for deployment, and more than 60 automated tests covering voice flows in all three languages."

---

## 6. Why it's more than a demo (4:10 to 4:40)

**[SLIDE]** "Real accounting rules, not a toy." Two columns:

| Billing | Business |
|---|---|
| CGST + SGST / IGST split by state | Customers, suppliers, products, all by voice |
| Batches, expiry, FEFO stock | Up to 5 godowns with stock per location |
| Free qty, scheme %, MRP, rate types | Account groups & ledgers (PAN, GSTIN, IFSC validated) |
| Cash / UPI / credit (udhaar) split with credit limit | Sales & purchase returns |
| Tax inclusive / exclusive / no tax, round off | Dashboard + "ask your business" questions |

**SAY:**
> "This isn't just speech-to-text on a form. It follows real accounting rules: CGST/SGST or IGST depending on the state, batch and expiry tracking with first-expiry-first-out, credit limits for udhaar customers, returns, and multiple godowns. And every master, from customers and products to ledgers, can be created by voice, by typing, or with a form, and you can mix all three on one bill."

---

## 7. Impact and what's next (4:40 to 5:00)

**[SLIDE]** Pilot targets:
- **≥ 50%** less time per bill
- **≥ 90%** of common commands understood
- **≥ 80%** of testers prefer voice over typing

Done this week: hands-free conversation mode, natural Indian voice, WhatsApp voice-note replies, PDF bills and udhaar reminders on WhatsApp, live voice-quality metrics.
Next: per-shop accounts and roles · more languages (Gujarati, Tamil, Telugu) · offline speech

**SAY:**
> "Our goal for a pilot with 50 to 100 shops is to cut billing time in half and have most testers choose voice over typing.
>
> And we measure it: the dashboard shows the real time per bill and how many commands were understood. Next we're adding multi-shop accounts and more Indian languages.
>
> Billing should follow the way India talks, not the other way round. **Bolo, bill bano.** Thank you!"

---

## 8. Q&A cheat sheet

**Q: What happens with noise or a heavy accent? Won't it make wrong bills?**
> "We designed for that. The recognised text is always on screen, ambiguous matches become a numbered question, unclear speech never edits the bill, there's undo, and nothing is saved without an explicit yes. It asks; it never guesses."

**Q: Isn't calling an LLM on every command expensive and slow?**
> "We don't. Most commands are handled by our rule parser, which is instant and costs nothing. The LLM is only a fallback for complex sentences, and the app works without any LLM key at all."

**Q: Can the LLM hallucinate and corrupt data?**
> "No. It only returns JSON actions from a fixed schema. We validate every action and run it through the same executor as the rules, with the same stock, GST and credit checks."

**Q: Which languages?**
> "Hindi, Marathi, English, any mix, and Devanagari script. The normalizer is built so more languages can be added through the lexicon."

**Q: Does it work offline?**
> "Not yet. Browser speech recognition needs internet and Chrome or Edge. Offline speech is on the roadmap."

**Q: How is this different from Tally / Vyapar / existing billing apps?**
> "Those are form-first and English-first, and voice is at most a search box. CounterTalk is voice-first: a whole bill, including multi-action sentences, clarifying questions and confirmation, can be done without touching the keyboard, and it also works on WhatsApp."

**Q: Is the data secure? Multi-user?**
> "There's login today. Per-shop data separation and owner/staff roles are next on our roadmap."

**Q: Business model?**
> "A low monthly subscription per shop (freemium for a limited number of bills), with distributor and agri-input dealer networks as a channel, since they already work with thousands of retailers."
> *(Change this to match your team's actual plan.)*

**Q: How did you test it?**
> "More than 60 automated tests: voice flows in Hindi, Marathi and Devanagari, undo, batches and FEFO, tax split, payments, returns, masters, WhatsApp and the LLM fallback."

---

## 9. Timing summary

| Section | Time |
|---|---|
| Hook | 0:30 |
| Problem | 0:30 |
| Solution | 0:30 |
| Live demo | 2:00 |
| How it works | 0:40 |
| More than a demo | 0:30 |
| Impact & close | 0:20 |
| **Total** | **~5:00** |

**If you only have 3 minutes:** keep Hook (short), Solution, demo steps 1, 2, 3 and 5, one line on "rules first, LLM only returns validated JSON", then the closing line.
