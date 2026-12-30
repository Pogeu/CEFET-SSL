(() => {
  "use strict";

  const canvas = document.querySelector("#pitch");
  const ctx = canvas.getContext("2d");
  const $ = (selector) => document.querySelector(selector);
  const FIELD = { width: 9, height: 6, goalHalf: 0.55 };
  const CONTROLLED_ID = 1;
  const PLAYER_SPEED = 1.6;
  const ACTION_LABELS = { intercept: "Interceptar", align: "Alinhar", advance: "Conduzir", pass: "Passe preditivo", shoot: "Finalizar", protect: "Proteger posse" };
  const keys = new Set();
  let policy = null;
  let mode = "manual";
  let policyMode = "trained";
  let paused = false;
  let lastFrame = performance.now();
  let lastUi = 0;
  let decision = "Interceptar";
  let eventMessage = "Bola no centro. Comece a jogar.";
  let simTime = 0;
  let remaining = 120;
  let score = { blue: 0, yellow: 0 };
  let roundNumber = 1;
  let goalFreeze = 0;
  let ball = { x: 0, y: 0, vx: 0, vy: 0 };
  let players = [];
  let owner = null;

  function setKickoff() {
    if (mode === "manual") {
      const human = players.find((player) => player.team === "blue" && player.id === CONTROLLED_ID);
      if (human) {
        owner = { team: "blue", id: CONTROLLED_ID };
        ball = { x: human.x + Math.cos(human.heading) * 0.17, y: human.y + Math.sin(human.heading) * 0.17, vx: 0, vy: 0 };
        return;
      }
    }
    owner = null;
    ball = { x: 0, y: 0, vx: 0, vy: 0 };
  }

function startNewRound() {
    roundNumber += 1;
    makePlayers();
    setKickoff();
    decision = mode === "manual" ? "Controle manual" : "Aguardando disputa";
    eventMessage = mode === "manual"
      ? `Rodada ${roundNumber}: Azul #2 recebe a bola. Segure WASD ou as setas para jogar.`
      : `Rodada ${roundNumber} iniciada.`;
    renderUi();
  }

  function makePlayers() {
    const offsets = [
      [-3.85, 0], [-2.25, -1.65], [-2.25, 0], [-2.25, 1.65], [-0.75, -0.8], [-0.75, 0.8],
    ];
    players = [];
    for (const team of ["blue", "yellow"]) {
      const direction = team === "blue" ? 1 : -1;
      offsets.forEach(([x, y], id) => {
        players.push({
          team,
          id,
          x: x * direction,
          y,
          heading: team === "blue" ? 0 : Math.PI,
          keeper: id === 0,
          vx: 0,
          vy: 0,
          speedFactor: 1,
        });
      });
    }
  }

  function resetMatch(resetScore = true) {
    roundNumber = 1;
    makePlayers();
    setKickoff();
    goalFreeze = 0;
    simTime = 0;
    remaining = 120;
    paused = false;
    if (resetScore) score = { blue: 0, yellow: 0 };
    decision = mode === "manual" ? "Controle manual" : "Aguardando disputa";
    eventMessage = mode === "manual"
      ? "Azul #2 começa com a bola. Clique no campo e segure WASD ou setas."
      : "Partida automática iniciada em cenário reproduzível.";
    $("#pause-button").textContent = "Pausar";
    renderUi();
  }

  function distance(a, b) { return Math.hypot(a.x - b.x, a.y - b.y); }
  function clamp(value, min, max) { return Math.max(min, Math.min(max, value)); }
  function angleTo(a, b) { return Math.atan2(b.y - a.y, b.x - a.x); }
  function angleError(a, b) { return Math.abs((a - b + Math.PI) % (2 * Math.PI) - Math.PI); }
  function moveToward(player, target, speed, dt) {
    const dx = target.x - player.x;
    const dy = target.y - player.y;
    const d = Math.hypot(dx, dy);
    if (d < 0.015) {
      player.vx = 0;
      player.vy = 0;
      return;
    }
    const oldX = player.x;
    const oldY = player.y;
    player.heading = Math.atan2(dy, dx);
    const step = Math.min(d, speed * (player.speedFactor || 1) * dt);
    player.x += (dx / d) * step;
    player.y += (dy / d) * step;
    player.x = clamp(player.x, -4.35, 4.35);
    player.y = clamp(player.y, -2.85, 2.85);
    player.vx = dt > 0 ? (player.x - oldX) / dt : 0;
    player.vy = dt > 0 ? (player.y - oldY) / dt : 0;
  }
  function teamPlayers(team) { return players.filter((p) => p.team === team); }
  function opponents(team) { return players.filter((p) => p.team !== team); }
  function nearestPlayer(list, point) { return list.reduce((best, p) => distance(p, point) < distance(best, point) ? p : best, list[0]); }
  function nearestOpponent(player) { return nearestPlayer(opponents(player.team), player); }
  function getOwner() { return owner ? players.find((p) => p.team === owner.team && p.id === owner.id) : null; }

  function tacticalState(player, defender) {
    const attack = player.team === "blue" ? 1 : -1;
    const d = distance(player, ball);
    const db = d < 0.18 ? 0 : d < 0.7 ? 1 : 2;
    const progress = ball.x * attack;
    const xb = progress < -1.0 ? 0 : progress < 1.7 ? 1 : 2;
    const pressure = distance(player, defender) < 0.7 ? 1 : 0;
    const target = owner && owner.team === player.team ? { x: 4.5 * attack, y: 0 } : ball;
    const abError = angleError(player.heading, angleTo(player, target));
    const ab = abError < 0.25 ? 0 : abError < 0.7 ? 1 : 2;
    return `h${owner && owner.team === player.team ? 1 : 0}-d${db}-x${xb}-p${pressure}-a${ab}`;
  }

  function heuristic(state) {
    const values = Object.fromEntries(state.split("-").map((part) => [part[0], Number(part.slice(1))]));
    if (!values.h) return values.d === 0 && values.a > 0 ? "align" : "intercept";
    if (values.x === 2 && values.p === 0 && values.a < 2) return "shoot";
    if (values.p) return "pass";
    return "advance";
  }

  function chooseAction(player, defender) {
    const state = tacticalState(player, defender);
    if (policyMode === "trained" && policy?.actions?.[state]) return policy.actions[state];
    return heuristic(state);
  }

  function predictedPassTarget(player) {
    const teammates = teamPlayers(player.team).filter((p) => p.id !== player.id && (p.x - player.x) * (player.team === "blue" ? 1 : -1) > 0.25);
    if (!teammates.length) return null;
    const target = teammates.reduce((best, p) => {
      const progress = (p.x - player.x) * (player.team === "blue" ? 1 : -1);
      const laneRisk = opponents(player.team).some((o) => distance(o, { x: (player.x + p.x) / 2, y: (player.y + p.y) / 2 }) < 0.42) ? 1.2 : 0;
      const score = progress - Math.abs(p.y - player.y) * 0.18 - laneRisk;
      return score > best.score ? { player: p, score } : best;
    }, { player: teammates[0], score: -Infinity }).player;
    const lead = { x: clamp(target.x + target.vx * 0.4, -4.1, 4.1), y: clamp(target.y + target.vy * 0.4, -2.7, 2.7) };
    return { player: target, point: lead };
  }

  function kick(player, target, power, label) {
    const angle = angleTo(ball, target);
    const executedPower = power;
    ball.vx = Math.cos(angle) * executedPower;
    ball.vy = Math.sin(angle) * executedPower;
    ball.x += Math.cos(angle) * 0.12;
    ball.y += Math.sin(angle) * 0.12;
    owner = null;
    decision = label;
    eventMessage = `${player.team === "blue" ? "Azul" : "Amarelo"} #${player.id + 1}: ${label.toLowerCase()}.`;
  }

  function getKickTarget(player) {
    const attack = player.team === "blue" ? 1 : -1;
    const goal = { x: attack * 4.5, y: clamp(-ball.y * 0.18, -0.4, 0.4) };
    const pressure = distance(player, nearestOpponent(player)) < 0.7;
    const laneBlocked = opponents(player.team).some((p) => Math.abs(p.y - ball.y) < 0.42 && (p.x - ball.x) * attack > 0 && (p.x - ball.x) * attack < 2.8);
    if (Math.abs(ball.y) < 0.52 && (4.5 - ball.x * attack) < 3.1 && !laneBlocked) return { target: goal, type: "shoot" };
    const pass = predictedPassTarget(player);
    if (pass && (pressure || laneBlocked)) return { target: pass.point, type: "pass" };
    if (pass && (4.5 - ball.x * attack) > 3.7 && Math.abs(ball.y) > 1.1) return { target: pass.point, type: "pass" };
    return { target: { x: attack * 4.3, y: 0 }, type: "advance" };
  }

  function applyCarrierAction(player, action, dt) {
    const attack = player.team === "blue" ? 1 : -1;
    const defender = nearestOpponent(player);
    const distGoal = 4.5 - ball.x * attack;
    const laneBlocked = opponents(player.team).some((p) => Math.abs(p.y - ball.y) < 0.45 && (p.x - ball.x) * attack > 0 && (p.x - ball.x) * attack < 3.2);
    if (action === "shoot" && distGoal < 3.7 && Math.abs(ball.y) < 1.2 && !laneBlocked) {
      kick(player, { x: attack * 4.8, y: 0 }, 6.1, ACTION_LABELS.shoot);
      return;
    }
    if (action === "pass") {
      const pass = predictedPassTarget(player);
      if (pass && !opponents(player.team).some((p) => distance(p, { x: (player.x + pass.point.x) / 2, y: (player.y + pass.point.y) / 2 }) < 0.43)) {
        kick(player, pass.point, clamp(distance(player, pass.point) * 1.2, 3.0, 5.2), ACTION_LABELS.pass);
        return;
      }
    }
    if (action === "protect" && distance(player, defender) < 0.72) {
      player.heading = angleTo(player, { x: -attack, y: player.y > 0 ? -1 : 1 });
      ball.x = player.x + Math.cos(player.heading) * 0.16;
      ball.y = player.y + Math.sin(player.heading) * 0.16;
      decision = ACTION_LABELS.protect;
      return;
    }
    const target = action === "align" ? { x: player.x + attack * 0.24, y: ball.y } : { x: attack * 4.25, y: clamp(ball.y * 0.45, -1.5, 1.5) };
    moveToward(player, target, action === "align" ? 0.65 : 1.28, dt);
    ball.x = player.x + attack * 0.17;
    ball.y = clamp(player.y + Math.sin(player.heading) * 0.12, -2.8, 2.8);
    ball.vx = 0;
    ball.vy = 0;
    decision = action === "align" ? ACTION_LABELS.align : ACTION_LABELS.advance;
  }

  function moveSupport(player, carrier, dt) {
    const attack = player.team === "blue" ? 1 : -1;
    if (player.keeper) {
      const ownGoal = -attack * 4.05;
      const predictedY = Math.abs(ball.vx) > 0.4 && (ball.x - player.x) * attack < 0 ? ball.y + ball.vy * Math.abs((ownGoal - ball.x) / ball.vx) : ball.y;
      moveToward(player, { x: ownGoal, y: clamp(predictedY, -0.48, 0.48) }, 1.35, dt);
      return;
    }
    if (carrier && carrier.team === player.team) {
      const lane = player.id % 2 ? -1 : 1;
      moveToward(player, { x: clamp(carrier.x + attack * (0.7 + (player.id % 3) * 0.38), -4.0, 4.0), y: clamp(carrier.y + lane * (0.8 + (player.id % 2) * 0.25), -2.6, 2.6) }, 1.15, dt);
    } else if (carrier) {
      const mark = teamPlayers(player.team).filter((p) => !p.keeper).reduce((best, p) => distance(p, carrier) < distance(best, carrier) ? p : best, teamPlayers(player.team).find((p) => !p.keeper));
      if (mark?.id === player.id) moveToward(player, carrier, 1.35, dt);
      else moveToward(player, { x: clamp(carrier.x + attack * 0.5, -4.0, 4.0), y: clamp(ball.y + (player.id - 2.5) * 0.52, -2.6, 2.6) }, 1.0, dt);
    } else {
      const chase = nearestPlayer(teamPlayers(player.team).filter((p) => !p.keeper), ball);
      if (chase?.id === player.id) moveToward(player, ball, 1.5, dt);
      else moveToward(player, { x: clamp(ball.x - attack * (0.8 + (player.id % 2) * 0.4), -4, 4), y: clamp(ball.y + (player.id - 2.5) * 0.4, -2.6, 2.6) }, 0.85, dt);
    }
  }

  function updateHuman(player, dt) {
    const oldX = player.x;
    const oldY = player.y;
    let dx = (keys.has("d") || keys.has("arrowright") ? 1 : 0) - (keys.has("a") || keys.has("arrowleft") ? 1 : 0);
    let dy = (keys.has("s") || keys.has("arrowdown") ? 1 : 0) - (keys.has("w") || keys.has("arrowup") ? 1 : 0);
    const magnitude = Math.hypot(dx, dy);
    if (magnitude) {
      dx /= magnitude; dy /= magnitude;
      player.heading = Math.atan2(dy, dx);
      player.x = clamp(player.x + dx * 2.15 * (player.speedFactor || 1) * dt, -4.35, 4.35);
      player.y = clamp(player.y + dy * 2.15 * (player.speedFactor || 1) * dt, -2.85, 2.85);
    }
    player.vx = dt > 0 ? (player.x - oldX) / dt : 0;
    player.vy = dt > 0 ? (player.y - oldY) / dt : 0;
    if (owner?.team === "blue" && owner.id === player.id) {
      ball.x = player.x + Math.cos(player.heading) * 0.17;
      ball.y = player.y + Math.sin(player.heading) * 0.17;
    }
  }

  function update(dt) {
    if (paused) return;
    if (goalFreeze > 0) {
      goalFreeze -= dt;
      if (goalFreeze <= 0) startNewRound();
      return;
    }
    if (remaining <= 0) return;
    simTime += dt;
    remaining = Math.max(0, remaining - dt);
    const carrier = getOwner();
    for (const player of players) {
      if (mode === "manual" && player.team === "blue" && player.id === CONTROLLED_ID) {
        updateHuman(player, dt);
        continue;
      }
      if (carrier && carrier.team === player.team && carrier.id === player.id) {
        const action = chooseAction(player, nearestOpponent(player));
        applyCarrierAction(player, action, dt);
        continue;
      }
      moveSupport(player, carrier, dt);
    }

    if (!owner) {
      ball.x += ball.vx * dt;
      ball.y += ball.vy * dt;
      const drag = Math.pow(0.984, dt * 60);
      ball.vx *= drag; ball.vy *= drag;
      if (Math.abs(ball.vx) < 0.04) ball.vx = 0;
      if (Math.abs(ball.vy) < 0.04) ball.vy = 0;
      if (Math.abs(ball.y) > 2.85) { ball.y = clamp(ball.y, -2.85, 2.85); ball.vy *= -0.55; }
      if (Math.abs(ball.x) > 4.5) {
        const scoring = ball.x > 0 ? "blue" : "yellow";
        if (Math.abs(ball.y) < FIELD.goalHalf) {
          score[scoring] += 1;
          eventMessage = `GOL ${scoring === "blue" ? "AZUL" : "AMARELO"}! Placar ${score.blue} a ${score.yellow}. Próxima rodada em instantes.`;
          goalFreeze = 0.55;
          ball.vx = 0; ball.vy = 0;
          renderUi();
          return;
        } else {
          ball.x = Math.sign(ball.x) * 4.45; ball.vx *= -0.42;
        }
      }
      const candidate = nearestPlayer(players, ball);
      const catchSpeed = Math.hypot(ball.vx, ball.vy);
      if (distance(candidate, ball) < (candidate.keeper ? 0.3 : 0.2) && catchSpeed < 5.0) {
        owner = { team: candidate.team, id: candidate.id };
        ball.vx = 0; ball.vy = 0;
        eventMessage = `${candidate.team === "blue" ? "Azul" : "Amarelo"} #${candidate.id + 1} dominou a bola.`;
      }
    } else {
      const carrierNow = getOwner();
      if (carrierNow) {
        ball.x = carrierNow.x + Math.cos(carrierNow.heading) * 0.17;
        ball.y = carrierNow.y + Math.sin(carrierNow.heading) * 0.17;
      } else owner = null;
    }
    if (remaining === 0) {
      paused = true;
      eventMessage = `Fim de jogo: ${score.blue} a ${score.yellow}.`;
      $("#pause-button").textContent = "Continuar";
    }
  }

  function worldToCanvas(point) {
    const marginX = canvas.width * 0.055;
    const marginY = canvas.height * 0.055;
    const scaleX = (canvas.width - marginX * 2) / FIELD.width;
    const scaleY = (canvas.height - marginY * 2) / FIELD.height;
    return { x: marginX + (point.x + FIELD.width / 2) * scaleX, y: marginY + (point.y + FIELD.height / 2) * scaleY, scaleX, scaleY };
  }

  function drawField() {
    const w = canvas.width, h = canvas.height;
    ctx.clearRect(0, 0, w, h);
    const g = ctx.createLinearGradient(0, 0, w, h); g.addColorStop(0, "#10574b"); g.addColorStop(1, "#0b4038"); ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
    const a = worldToCanvas({ x: -4.5, y: -3 }), b = worldToCanvas({ x: 4.5, y: 3 });
    const x = a.x, y = a.y, fw = b.x - a.x, fh = b.y - a.y;
    ctx.strokeStyle = "rgba(220,255,239,.48)"; ctx.lineWidth = 2; ctx.strokeRect(x, y, fw, fh);
    ctx.beginPath(); ctx.moveTo(w / 2, y); ctx.lineTo(w / 2, y + fh); ctx.stroke();
    ctx.beginPath(); ctx.arc(w / 2, h / 2, fw * 0.105, 0, Math.PI * 2); ctx.stroke();
    for (const sign of [-1, 1]) {
      const gx = sign < 0 ? x : x + fw - fw * 0.085;
      ctx.strokeRect(gx, y + fh * 0.32, fw * 0.085, fh * 0.36);
      const goalX = sign < 0 ? x - fw * 0.035 : x + fw;
      ctx.fillStyle = "rgba(205,235,232,.12)"; ctx.fillRect(goalX, h / 2 - fh * 0.092, fw * 0.035, fh * 0.184);
      ctx.strokeStyle = "rgba(225,248,240,.55)"; ctx.strokeRect(goalX, h / 2 - fh * 0.092, fw * 0.035, fh * 0.184);
    }
    ctx.fillStyle = "rgba(210,250,230,.08)"; ctx.fillRect(x, y, fw / 2, fh);
  }

  function drawRobot(player) {
    const p = worldToCanvas(player);
    const radius = canvas.width * 0.018;
    const color = player.team === "blue" ? "#398df4" : "#f2b93c";
    ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(player.heading);
    ctx.shadowColor = color; ctx.shadowBlur = player.team === "blue" && player.id === CONTROLLED_ID ? 16 : 6;
    ctx.fillStyle = color; ctx.beginPath(); ctx.arc(0, 0, radius, 0, Math.PI * 2); ctx.fill();
    ctx.shadowBlur = 0; ctx.strokeStyle = player.keeper ? "#fff3ce" : "rgba(255,255,255,.78)"; ctx.lineWidth = Math.max(2, radius * 0.14); ctx.stroke();
    ctx.fillStyle = "#10202a"; ctx.beginPath(); ctx.moveTo(radius * 0.65, 0); ctx.lineTo(radius * 0.05, -radius * 0.27); ctx.lineTo(radius * 0.05, radius * 0.27); ctx.closePath(); ctx.fill();
    ctx.rotate(-player.heading); ctx.fillStyle = "#fff"; ctx.font = `700 ${Math.max(13, radius * 0.9)}px system-ui`; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(String(player.id + 1), 0, 0);
    if (mode === "manual" && player.team === "blue" && player.id === CONTROLLED_ID) {
      ctx.strokeStyle = "#9bf4df"; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(0, 0, radius * 1.45, 0, Math.PI * 2); ctx.stroke();
    }
    ctx.restore();
  }

  function render() {
    drawField();
    for (const player of players) drawRobot(player);
    const p = worldToCanvas(ball); const r = canvas.width * 0.008;
    ctx.fillStyle = "#fff1c8"; ctx.shadowColor = "#ffe39c"; ctx.shadowBlur = 11; ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, Math.PI * 2); ctx.fill(); ctx.shadowBlur = 0;
  }

  function renderUi() {
    $("#blue-score").textContent = score.blue;
    $("#yellow-score").textContent = score.yellow;
    const mins = Math.floor(remaining / 60); const secs = Math.floor(remaining % 60);
    $("#clock").textContent = `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
    const current = getOwner();
    $("#possession").textContent = current ? `${current.team === "blue" ? "Azul" : "Amarelo"} #${current.id + 1}` : "Solta";
    const human = players.find((player) => player.team === "blue" && player.id === CONTROLLED_ID);
    $("#controlled-position").textContent = human ? `x ${human.x.toFixed(2)} · y ${human.y.toFixed(2)} m` : "—";
    $("#decision").textContent = decision;
    $("#round-number").textContent = String(roundNumber);
    $("#event-message").textContent = eventMessage;
  }

  function frame(now) {
    const dt = Math.min(0.04, Math.max(0, (now - lastFrame) / 1000));
    lastFrame = now;
    update(dt);
    render();
    if (now - lastUi > 140) { renderUi(); lastUi = now; }
    requestAnimationFrame(frame);
  }

  function setMode(next) {
    mode = next;
    document.querySelectorAll("[data-mode]").forEach((button) => { const active = button.dataset.mode === mode; button.classList.toggle("active", active); button.setAttribute("aria-pressed", String(active)); });
    resetMatch(true);
  }
  function setPolicy(next) {
    policyMode = next;
    document.querySelectorAll("[data-policy]").forEach((button) => { const active = button.dataset.policy === policyMode; button.classList.toggle("active", active); button.setAttribute("aria-pressed", String(active)); });
    decision = next === "trained" ? "Q-learning tabular" : "Regras v0.4.1";
  }

  document.querySelectorAll("[data-mode]").forEach((button) => button.addEventListener("click", () => setMode(button.dataset.mode)));
  document.querySelectorAll("[data-policy]").forEach((button) => button.addEventListener("click", () => setPolicy(button.dataset.policy)));
  $("#pause-button").addEventListener("click", () => { paused = !paused; $("#pause-button").textContent = paused ? "Continuar" : "Pausar"; });
  $("#reset-button").addEventListener("click", () => resetMatch(true));
  canvas.addEventListener("pointerdown", () => canvas.focus());
  window.addEventListener("keydown", (event) => {
    const key = event.key.toLowerCase();
    if (["arrowup", "arrowdown", "arrowleft", "arrowright", " "].includes(key)) event.preventDefault();
    keys.add(key === " " ? "space" : key);
    if (event.repeat || mode !== "manual" || ![" ", "p"].includes(key)) return;
    const human = players.find((player) => player.team === "blue" && player.id === CONTROLLED_ID);
    if (!human) return;
    if (owner?.team !== "blue" || owner.id !== CONTROLLED_ID) {
      eventMessage = "Azul #2 está sem posse. Mova até a bola para dominá-la antes de chutar ou passar.";
      renderUi();
      return;
    }
    if (key === " ") {
      const target = { x: human.x + Math.cos(human.heading) * 4.8, y: human.y + Math.sin(human.heading) * 4.8 };
      kick(human, target, 6.2, ACTION_LABELS.shoot);
    }
    if (key === "p") {
      const pass = predictedPassTarget(human);
      if (pass) kick(human, pass.point, clamp(distance(human, pass.point) * 1.15, 3, 5), ACTION_LABELS.pass);
    }
  });
  window.addEventListener("keyup", (event) => keys.delete(event.key.toLowerCase() === " " ? "space" : event.key.toLowerCase()));
  window.addEventListener("blur", () => keys.clear());

  fetch("./politica.json", { cache: "no-store" }).then((response) => { if (!response.ok) throw new Error("politica.json não encontrado"); return response.json(); }).then((loaded) => {
    policy = loaded;
    const evaluation = loaded.evaluation || {};
    const trained = evaluation.trained_policy || {};
    const baseline = evaluation.baseline_heuristic || {};
    $("#policy-status").textContent = `Política carregada · ${loaded.training_episodes.toLocaleString("pt-BR")} episódios`;
    $("#trained-goals").textContent = `${trained.goals ?? "—"}/500`;
    $("#baseline-goals").textContent = `${baseline.goals ?? "—"}/500`;
    $("#metric-note").textContent = `${loaded.states_learned} estados aprendidos · cenário sintético 2D · semente ${loaded.seed}`;
  }).catch(() => { $("#policy-status").textContent = "Política não carregada · usando regras"; $("#policy-status").classList.add("fallback"); $("#metric-note").textContent = "Treine com python3 treinamento/treinar.py --export simulador/politica.json para carregar um modelo."; });

  resetMatch();
  requestAnimationFrame(frame);
})();
