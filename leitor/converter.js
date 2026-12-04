// Converte o conteúdo de um .FIT (já lido pelo fit-file-parser, modo "list") no registro curto
// que o painel usa — os mesmos campos que gerar_dashboard.py/enxugar() produz a partir do Garmin Connect.

// sport/sub_sport do FIT -> typeKey do Garmin Connect (o painel traduz o typeKey para português)
const TIPOS = {
  running: { generic: "running", treadmill: "treadmill_running", trail: "trail_running", track: "track_running",
    indoor_running: "treadmill_running", virtual_activity: "virtual_run" },
  cycling: { generic: "cycling", indoor_cycling: "indoor_cycling", spin: "indoor_cycling", road: "road_biking",
    mountain: "mountain_biking", gravel_cycling: "gravel_cycling", virtual_activity: "virtual_ride", e_bike_fitness: "e_bike_fitness" },
  swimming: { lap_swimming: "lap_swimming", open_water: "open_water_swimming", generic: "lap_swimming" },
  training: { strength_training: "strength_training", cardio_training: "indoor_cardio", yoga: "yoga", pilates: "pilates",
    flexibility_training: "yoga", hiit: "hiit", generic: "fitness_equipment" },
  fitness_equipment: { elliptical: "elliptical", stair_climbing: "stair_climbing", indoor_rowing: "indoor_rowing",
    treadmill: "treadmill_running", indoor_cycling: "indoor_cycling", generic: "fitness_equipment" },
  walking: { generic: "walking", indoor_walking: "walking", casual_walking: "walking", speed_walking: "walking" },
  hiking: { generic: "hiking" },
  rowing: { generic: "rowing", indoor_rowing: "indoor_rowing" },
  hiit: { generic: "hiit" },
  yoga: { generic: "yoga" },
  pilates: { generic: "pilates" },
};
export function tipoDe(sport, sub) {
  const t = TIPOS[sport];
  return (t && (t[sub] || t.generic)) || (sport ? String(sport) : "other");
}

const num = v => (typeof v === "number" && isFinite(v) && v > 0 ? v : 0);
const r = (v, d = 0) => { const f = 10 ** d; return Math.round(num(v) * f) / f; };
const pad = n => String(n).padStart(2, "0");
// "squatJump" ou "squat_jump" -> "SQUAT_JUMP" (o painel traduz os códigos de exercício)
const codigoEx = c => String(c || "unknown").replace(/([a-z])([A-Z])/g, "$1_$2").toUpperCase();

export function converter(d) {
  const s = (d.sessions || [])[0];
  if (!s || !s.start_time) return null;                       // não é atividade (ex.: arquivo de monitoramento diário)
  const ini = new Date(s.start_time);
  const act = d.activity || {};
  // hora local = UTC + (local_timestamp - timestamp) da mensagem de atividade
  const desloc = act.local_timestamp && act.timestamp ? new Date(act.local_timestamp) - new Date(act.timestamp) : 0;
  const loc = new Date(ini.getTime() + desloc);
  const dataLocal = `${loc.getUTCFullYear()}-${pad(loc.getUTCMonth() + 1)}-${pad(loc.getUTCDate())} ${pad(loc.getUTCHours())}:${pad(loc.getUTCMinutes())}`;

  const tipo = tipoDe(s.sport, s.sub_sport);
  const corridaOuCaminhada = ["running", "walking", "hiking"].includes(s.sport);
  const dist = num(s.total_distance), dur = num(s.total_timer_time) || num(s.total_elapsed_time);
  const vel = num(s.enhanced_avg_speed) || num(s.avg_speed) || (dist && dur ? dist / dur : 0);
  const am = (d.activity_metrics || [])[0] || {};
  const nome = (d.workout && d.workout.wkt_name) || s.sport_profile_name || "";

  const a = {
    id: Math.round(ini.getTime() / 1000),                      // o FIT não traz o id do Garmin Connect: o início em segundos identifica a atividade
    d: dataLocal, n: nome, t: tipo,
    s: Math.round(dur), km: Math.round(dist) / 1000,
    cal: r(s.total_calories), fc: r(s.avg_heart_rate), fcx: r(s.max_heart_rate),
    te: r(s.total_training_effect, 1), tan: r(s.total_anaerobic_training_effect, 1),
    elev: r(s.total_ascent),
    pot: r(s.avg_power), potn: r(s.normalized_power),
    vo2: s.sport === "running" ? r(am.vo2_max) : 0,
  };
  if (corridaOuCaminhada) {
    a.cad = r((num(s.avg_cadence) + num(s.avg_fractional_cadence)) * 2);   // FIT: passadas/min -> passos/min
    a.passos = r(num(s.total_cycles) * 2);
    a.pas = r(num(s.avg_step_length) / 10);                    // mm -> cm
    a.gct = r(s.avg_stance_time);                              // ms
    a.ov = r(num(s.avg_vertical_oscillation) / 10, 1);         // mm -> cm
    a.vr = r(s.avg_vertical_ratio, 1);                         // %
  }
  if (s.sub_sport === "elliptical" || s.sub_sport === "stair_climbing") a.cad = r((num(s.avg_cadence) + num(s.avg_fractional_cadence)) * 2);
  if (s.sport === "swimming") {
    a.swolf = r(s.avg_swolf);
    a.brc = r(s.avg_cadence);                                  // braçadas/min
    a.bd = r(s.avg_stroke_distance, 2);
  }
  const zona = (d.time_in_zone || []).find(z => z.reference_mesg === "session");
  if (zona && Array.isArray(zona.time_in_hr_zone)) {
    const z = zona.time_in_hr_zone.slice(1, 6).map(x => r(x)); // posição 0 = abaixo da zona 1
    if (z.some(Boolean)) a.z = z;
  }
  if (dist && vel) {
    if (s.sport === "swimming") { a.p100 = Math.round(100 / vel); a.bd = a.bd || 0; }
    else if (s.sport === "cycling") a.vel = Math.round(vel * 36) / 10;
    else a.pace = Math.round(1000 / vel);
  }
  if (tipo === "strength_training") {
    const por = {};
    for (const st of d.sets || []) {
      if (st.set_type !== "active") continue;
      // o relógio grava até 3 palpites por série; o Garmin Connect usa só o primeiro (os outros são alternativas)
      const cat = codigoEx((Array.isArray(st.category) ? st.category[0] : st.category) || "unknown");
      const o = por[cat] = por[cat] || [cat, 0, 0, 0, 0];
      const reps = num(st.repetitions), peso = num(st.weight);
      o[1] += 1; o[2] += reps; o[3] += reps * peso; o[4] = Math.max(o[4], peso);
    }
    a.ex = Object.values(por).map(o => [o[0], o[1], o[2], Math.round(o[3]), Math.round(o[4] * 10) / 10]);
    a.se = a.ex.reduce((t, x) => t + x[1], 0);
    a.re = a.ex.reduce((t, x) => t + x[2], 0);
  }
  for (const k of Object.keys(a)) if (!a[k] && !["id", "d", "n", "t", "s"].includes(k)) delete a[k];
  return a;
}

// dados do atleta que vêm nos arquivos (o mais recente prevalece)
export function perfilDe(d) {
  const up = d.user_profile || {}, um = (d.user_metrics || [])[0] || {}, s = (d.sessions || [])[0] || {};
  const am = (d.activity_metrics || [])[0] || {};
  return {
    quando: s.start_time ? new Date(s.start_time).getTime() : 0,
    nome: up.friendly_name || "", sexo: (up.gender || um.gender || "").toUpperCase(),
    peso: num(up.weight) || num(um.weight), alt: (num(up.height) || num(um.height)) * 100,
    idade: num(um.age), rhr: num(up.resting_heart_rate),
    vo2: s.sport === "running" ? num(am.vo2_max) || num(um.vo2_max) : 0,
  };
}
