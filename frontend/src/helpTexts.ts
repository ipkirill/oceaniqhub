/** Long-form parameter help. Kept separate from short UI labels. */

export const helpEn: Record<string, string> = {
  "hint.open": "What is this?",

  "help.sensor.water_temp":
    "Water temperature in the display tank or sump.\n\nTypical reef range: about 24.5–27°C. Sudden jumps often mean heater stuck ON, chiller failure, or a bad probe.\n\nOn Pi this is usually a DS18B20 (1-Wire) in a titanium sleeve.",
  "help.sensor.ph":
    "pH of the aquarium water.\n\nReef tanks usually sit around 7.9–8.4. It naturally rises by day (photosynthesis) and falls at night.\n\nNeeds regular calibration. Probe life is limited in saltwater — store wet and recalibrate often.",
  "help.sensor.salinity":
    "Salinity in ppt (parts per thousand).\n\nTarget for most reefs is ~35 ppt. Stable salinity matters more than chasing a perfect number.\n\nUsually derived from an EC/conductivity probe; keep the probe clean of salt crust.",
  "help.sensor.conductivity":
    "Electrical conductivity (µS/cm) of the water.\n\nThis is the raw signal behind salinity. Useful for diagnostics when SG/ppt look wrong after a probe fouling or temp compensation issue.",
  "help.sensor.sg":
    "Specific gravity (SG), approximated from salinity.\n\nCommon reef target ~1.025–1.026 at ~25°C. Prefer one standard (ppt or SG) and stick to it to avoid conversion confusion.",
  "help.sensor.orp":
    "ORP / redox potential in mV.\n\nRough indicator of water “oxidizing power”. Useful with ozone or to spot big organic swings — not a standalone health score.\n\nTypical hobby range often ~250–450 mV depending on setup.",
  "help.sensor.water_level":
    "Continuous sump water level (%).\n\nUsed for trends and top-off supervision. Rapid drops can mean evaporation, a stuck return, or a leak elsewhere.",
  "help.sensor.float_low":
    "Discrete LOW float in the sump.\n\nWhen ON, auto top-off is allowed to refill (if other safety checks pass). This is a hard level switch — more trustworthy than % alone for automation.",
  "help.sensor.float_high":
    "Discrete HIGH float in the sump.\n\nWhen ON, auto top-off is locked out to prevent overflow. Treat any HIGH trigger as urgent until you confirm the sump is safe.",
  "help.sensor.ato_reservoir":
    "Freshwater (RO/DI) top-off jug level for auto top-off.\n\nIf this runs empty, auto top-off cannot compensate evaporation and salinity will climb. Refill before the alarm threshold.",
  "help.sensor.leak":
    "Floor / cabinet leak sensor.\n\nIf wet, OceaniqHub enters emergency: return/top-off/doser/heater stop. Clear the water, dry the sensor, then press Normal to unlatch.",
  "help.sensor.air_temp":
    "Room air temperature near the system.\n\nHelps explain water heating/cooling load. Hot rooms make summer overheating more likely.",
  "help.sensor.air_humidity":
    "Room relative humidity.\n\nHigh humidity around a cabinet can mean poor ventilation or a hidden splash/leak. Also affects evaporation rate.",
  "help.sensor.cabinet_temp":
    "Temperature inside the stand/cabinet.\n\nHeat from ballasts, pumps and power supplies collects here. Too hot shortens electronics life — fans help.",
  "help.sensor.pressure":
    "Barometric pressure (hPa), typically from a BME280.\n\nNot critical for reef chemistry, but useful climate context and sensor health checks.",
  "help.sensor.return_current":
    "Electrical current drawn by the return pump (A).\n\nA sudden drop toward 0 A while the outlet is ON often means the pump failed or ran dry. A spike can mean a jam or dying bearings.",
  "help.sensor.system_power":
    "Estimated total system power (W).\n\nUseful for energy tracking and spotting devices left ON. On hardware this can come from current clamps / smart plugs.",

  "help.derived.temp_trend":
    "Rate of water temperature change (°C per hour).\n\nPositive = warming. A fast climb after lights-on can be normal; a climb with heater stuck ON is an emergency.",
  "help.derived.ph_swing":
    "pH amplitude since the hub started (max − min).\n\nLarge swings can mean weak buffering (low alkalinity), heavy photosynthesis, or probe noise.",
  "help.derived.salinity_delta":
    "Difference between measured salinity and your target.\n\nPositive = saltier than target (often from evaporation / empty auto top-off). Negative = fresher (over-auto top-off or water change).",
  "help.derived.ato_ml_today":
    "Estimated freshwater volume dosed by auto top-off today.\n\nProtected by a daily limit so a stuck float cannot empty the reservoir into the tank overnight.",
  "help.derived.evaporation":
    "Rough evaporation estimate (L/day) extrapolated from top-off usage.\n\nDepends on room climate, surface agitation and skimmer. Use as a trend, not a lab measurement.",
  "help.derived.heater_duty":
    "How many minutes the heater was ON today.\n\nHigh duty in a warm room may mean a failing heater relay or a probe reading too low.",
  "help.derived.days_since_wc":
    "Days since the last logged water change.\n\nWhen it reaches your interval, OceaniqHub raises a caution alarm. Open Water change to plan and log.",
  "help.derived.alk":
    "Alkalinity (dKH) from your manual test log.\n\nKey reef parameter for coral skeletal growth. Most reefs aim roughly 7–11 dKH — stability beats chasing a number.",
  "help.derived.ca":
    "Calcium (ppm) from your manual test log.\n\nTypical reef target ~400–450 ppm. Moves together with alkalinity when dosing two-part.",
  "help.derived.mg":
    "Magnesium (ppm) from your manual test log.\n\nTypical reef target ~1250–1400 ppm. Low Mg makes Ca/Alk harder to keep stable.",
  "help.derived.no3":
    "Nitrate (ppm) from the manual test log.\n\nULNS vs nutrient-rich targets vary; watch the trend more than a single number.",
  "help.derived.po4":
    "Phosphate (ppm) from the manual test log.\n\nOften tracked with NO₃; sudden spikes may mean overfeeding or dying organics.",
  "help.derived.drift_alk":
    "Weekly alkalinity change from spaced kit readings (~7 days apart).",
  "help.derived.drift_ca":
    "Weekly calcium change from the test log.",
  "help.derived.drift_mg":
    "Weekly magnesium change from the test log.",
  "help.derived.drift_no3":
    "Weekly nitrate change from the test log.",
  "help.derived.drift_po4":
    "Weekly phosphate change from the test log.",
  "help.derived.kwh_day":
    "Estimated daily energy use if current wattage stays similar.\n\nHelpful to compare lighting schedules and pump settings over time.",

  "help.actuator.return_pump":
    "Main return pump from sump to display.\n\nCritical for circulation and gas exchange. In emergency / some maintenance modes it is forced OFF.",
  "help.actuator.wavemaker":
    "Flow / wavemaker pump (e.g. Jebao).\n\nPaused in Feed mode so food is not blown into overflows immediately.",
  "help.actuator.skimmer":
    "Protein skimmer.\n\nOften scheduled night-off to reduce noise and microbubbles. Auto note shows why it is ON/OFF.",
  "help.actuator.heater":
    "Immersion heater controlled with hysteresis around target temperature.\n\nNever leave an unattended heater without a working probe and high-temp cutoff.",
  "help.actuator.cooler":
    "Fans or chiller assist.\n\nTurns ON when water is above the cooler setpoint. Essential in warm climates.",
  "help.actuator.ato":
    "Auto top-off — freshwater refill for evaporation.\n\nSupervised by floats, jug level and daily ml limit. Paused in Feed / Maintenance / Emergency.",
  "help.actuator.doser":
    "Peristaltic doser (e.g. Jebao MD) for Alk/Ca/Mg/additives.\n\nThe hub runs the daily schedule, inter-channel delays and bottle remaining — even on mock/Jebao.",
  "help.actuator.lights":
    "Radion-style lights via BLE mock bridge.\n\nHub drives scenes: schedule intensity, feed dim, moon, emergency dim. Full Mobius spectrum editor is later.",

  "help.device.lights.driver":
    "radion_ble / mock use the Radion bridge. schedule is photoperiod-only without BLE state.",
  "help.device.lights.model":
    "Fixture family label for the UI (XR15 / XR30 / G5 / G6). Does not change mock behaviour yet.",
  "help.device.lights.ble":
    "Bluetooth address of the fixture. Mock accepts any string; real BLE later on Pi.",
  "help.device.lights.on":
    "Local time when daytime intensity starts (photoperiod).",
  "help.device.lights.off":
    "Local time when daytime intensity ends. Moon can take over after this if enabled.",
  "help.device.lights.intensity":
    "Daytime intensity % applied during the photoperiod (schedule scene).",
  "help.device.lights.feed_dim":
    "Intensity % while the hub is in Feed mode (if dim-on-feed is enabled).",
  "help.device.lights.apply_feed_dim":
    "When ON, Feed mode dims lights to Feed dim %. When OFF, schedule/moon continues.",
  "help.device.lights.emergency_dim":
    "Intensity during Emergency (0 = fully off). Used when Apply emergency dim is ON.",
  "help.device.lights.emergency_off":
    "When ON, Emergency forces emergency dim %. When OFF, lights keep schedule behaviour.",
  "help.device.lights.moon":
    "After lights-off, keep a low moon intensity instead of full off.",
  "help.device.lights.moon_pct":
    "Moon intensity % outside the photoperiod when moon mode is ON.",

  "help.mode.feed":
    "Feed: pauses wavemaker and top-off. Use Quick/Normal/Long presets, Extend +5, Food landed, or End feed early.",
  "help.mode.maintenance":
    "Maintenance: pauses pumps/top-off/doser/heater for safe hands-on work in the sump or display.",
  "help.mode.normal":
    "Normal: clears Feed/Maintenance and unlatches Emergency after you fixed the cause (e.g. dried a leak sensor).",

  "help.field.hero_title":
    "Short title under the OceaniqHub brand on the dashboard (tank name / nickname).",
  "help.field.tank_volume":
    "System water volume in litres. Used in copy and later for dosing math.",
  "help.field.aquarium_description":
    "Free-text description of the aquarium shown in the dashboard hero.",
  "help.field.system_description":
    "Free-text description of what OceaniqHub / your gear does, shown under the aquarium blurb.",
  "help.field.target_temp":
    "Desired water temperature. Heater uses hysteresis around this value.",
  "help.field.hysteresis":
    "Heater dead-band (°C). Example: target 25.5 and hysteresis 0.3 → heat below 25.2, stop above 25.8. Prevents rapid relay clicking.",
  "help.field.cooler_above":
    "Water temperature at/above which cooler/fans turn ON.",
  "help.field.target_salinity":
    "Salinity setpoint (ppt) used for the “vs target” derived metric and future top-off/saltwater logic.",
  "help.field.lights_on":
    "Local time when lights should turn ON (photoperiod start).",
  "help.field.lights_off":
    "Local time when lights should turn OFF (photoperiod end).",
  "help.field.ato_daily":
    "Hard daily cap (ml) for top-off volume. Protects against a stuck float emptying the reservoir.",
  "help.field.feed_duration":
    "Duration for the Normal feed preset (minutes). Quick=5, Long=30. Auto-resumes pumps/top-off when the timer ends.",
  "help.field.alk":
    "Last measured alkalinity (dKH). Prefer the Tests page for full history.",
  "help.field.ca":
    "Last measured calcium (ppm). Prefer logging via Tests so trends stay accurate.",
  "help.field.mg":
    "Last measured magnesium (ppm). Prefer logging via Tests so trends stay accurate.",
  "help.field.no3":
    "Latest nitrate (ppm). Settings override does not create a history entry — use Tests.",
  "help.field.po4":
    "Latest phosphate (ppm). Settings override does not create a history entry — use Tests.",
  "help.field.last_wc":
    "Date of the last water change. Prefer logging via the Water change page so history stays accurate.",
  "help.field.wc_interval":
    "Days between water changes before the Caution reminder fires.",
  "help.field.wc_pct":
    "Usual water-change percentage — default for the planner calculator.",
  "help.field.salt_g_per_l":
    "Grams of salt mix per litre of new water (brand-dependent; ~35 g/L is a common starting point at 35 ppt).",

  "help.probe.interval":
    "How often this probe should be recalibrated (days). Overdue raises a Caution alarm.",
  "help.probe.life":
    "Expected service life in days from install date. Past this → aging Caution.",
  "help.probe.installed_on":
    "When the probe was put in service. Used for aging only.",
  "help.probe.notes":
    "Free-text health notes (brand, serial, last buffer set, drift observations).",

  "help.device.ato.max_run":
    "Hard cap on continuous top-off ON time per cycle. Hits cooldown after.",
  "help.device.ato.cooldown":
    "Seconds top-off must stay OFF after a cycle ends or max-run trips.",
  "help.device.ato.daily":
    "Hard daily volume cap (ml). Protects against a stuck float.",
  "help.device.ato.rate":
    "Assumed pump rate (ml/min) for volume accounting.",
  "help.device.ato.res_alarm":
    "Jug % below which top-off is blocked.",
  "help.device.ato.res_cap":
    "Full top-off jug volume (L). Used for litres remaining and days-left estimate.",
  "help.device.ato.sal_lock":
    "If ON, a salinity rise during top-off locks top-off until recovery or Clear.",
  "help.device.ato.sal_rise":
    "ppt rise from cycle baseline that triggers salinity lock.",

  "help.device.doser.delay":
    "Seconds to wait after one channel finishes before the next queued channel starts.",
  "help.device.doser.prime":
    "Prime volume (ml) for tubing fill — stored for operators; not auto-run by the hub yet.",
  "help.device.doser.pause_maint":
    "When ON, dosing pauses while the hub is in Maintenance mode.",
  "help.device.doser.pause_emerg":
    "When ON, dosing pauses in Emergency (safety stop).",
  "help.device.doser.ch_name":
    "Display name for this channel (Alk / Ca / Mg).",
  "help.device.doser.ml_day":
    "Total ml/day for this channel. Split evenly across dose times.",
  "help.device.doser.ml_min":
    "Pump rate (ml/min). Sets how long each pulse lasts in the mock scheduler.",
  "help.device.doser.bottle":
    "Full bottle volume (ml). Refill resets remaining to this.",
  "help.device.doser.remaining":
    "Reagent left (ml). Depleted after each completed dose; low → Caution alarm.",
  "help.device.doser.calib":
    "Calibration multiplier on each dose size (1.0 = nominal).",
  "help.device.doser.times":
    "Local HH:MM slots when this channel doses. Daily volume is split across them.",

  "help.device.skimmer.night_off":
    "Turn the skimmer off during quiet night hours to cut noise and microbubbles.",
  "help.device.skimmer.night_start":
    "Local time when night-off begins (skimmer stops if Night off is ON).",
  "help.device.skimmer.night_end":
    "Local time when night-off ends and the skimmer can run again.",
  "help.device.skimmer.air":
    "Manual air-valve target % for mock / future drivers. Does not auto-tune foam.",
  "help.device.skimmer.cup_days":
    "Days between cup cleans. Hub raises a Caution when this interval is exceeded.",
  "help.device.skimmer.last_clean":
    "Date of the last cup empty/clean. Use Cup cleaned on the live strip to reset.",
  "help.device.skimmer.cup_level":
    "Your estimate of how full the cup is (0–100%). Not a sensor — update by eye.",
  "help.device.skimmer.cup_alarm":
    "Caution when cup level % reaches this threshold.",

  "help.derived.skimmer_cup_days":
    "Days since the skimmer cup was last cleaned. Hint shows the clean interval and your level estimate.",

  "help.derived.ato_reservoir_l":
    "Estimated freshwater left = jug capacity × level %.",
  "help.derived.ato_days_remaining":
    "Rough days of top-off water left at today’s evaporation rate.",

  "help.cloud.enabled":
    "When ON, the hub queues journal/alarms/config for Oceaniq Cloud. Control stays local if the link drops.",
  "help.cloud.base_url":
    "HTTPS base of the Go cloud API (no trailing slash). Example: https://cloud.example.com",
  "help.cloud.tank_id":
    "Stable aquarium id in the cloud (multi-tank). Issued when you enroll this hub.",
  "help.cloud.device_token":
    "Bearer token for this device. Stored in CLOUD_DEVICE_TOKEN / process env — never shown in full after save.",
  "help.cloud.verify_tls":
    "Reject invalid TLS certificates. Turn off only for lab HTTP with CLOUD_ALLOW_INSECURE.",
  "help.cloud.sd_mode":
    "always = current Mac/dev behaviour. essential_offline = write tank/devices/probes to SD only when cloud is down. memory = never write SD.",
  "help.cloud.sync_journal": "Push operator journal events to the cloud outbox.",
  "help.cloud.sync_alarms": "Send alarm history to the cloud.",
  "help.cloud.sync_config": "Push config JSON snapshots when they change.",
  "help.cloud.sync_sensors": "Optional downsampled sensor samples (off by default — high volume).",
  "help.ha.enabled":
    "Connect to the MQTT broker and publish Home Assistant discovery + state. Stored in config/ha.json (seeded from MQTT_* env on first run).",
  "help.ha.host": "Broker hostname or IP (Mosquitto / HA MQTT add-on).",
  "help.ha.port": "Usually 1883.",
  "help.ha.username": "Optional MQTT username.",
  "help.ha.password": "Optional MQTT password — write-only; leave blank to keep the current one.",
  "help.ha.topic_prefix": "State topics live under {prefix}/… (default oceaniqhub).",
  "help.ha.discovery_prefix": "HA MQTT discovery root (default homeassistant).",
  "help.ha.sync_sensors": "Publish live sensor readings with HA discovery.",
  "help.ha.sync_actuators": "Publish actuator ON/OFF as MQTT switches.",
  "help.ha.sync_derived": "Publish numeric derived metrics.",
  "help.ha.sync_mode": "Publish operating mode (normal / feed / maintenance / …).",
  "help.ha.sync_alarms":
    "Publish the alarm summary and a binary_sensor per alarm (ON while active).",
  "help.ha.sync_alarm_events":
    "Also publish every alarm event on oceaniqhub/alarms/event for automations.",
  "help.ha.alarm_priorities":
    "Comma-separated priorities to publish: E,A,W,C. Example E,A for emergencies and alarms only.",
};

export const helpRu: Record<string, string> = {
  "hint.open": "Что это?",

  "help.sensor.water_temp":
    "Температура воды в аквариуме или сампе.\n\nОбычный диапазон рифа: примерно 24.5–27°C. Резкий скачок часто значит залипший нагреватель, отказ охлаждения или сбой датчика.\n\nНа Pi обычно DS18B20 (1-Wire) в титановой гильзе.",
  "help.sensor.ph":
    "pH воды.\n\nУ рифа чаще 7.9–8.4. Днём растёт (фотосинтез), ночью падает.\n\nНужна регулярная калибровка. Электрод в соли служит ограниченно — храните влажным и калибруйте часто.",
  "help.sensor.salinity":
    "Солёность в ppt.\n\nЦель большинства рифов ~35 ppt. Важнее стабильность, чем идеальная цифра.\n\nОбычно считается из EC-зонда; держите датчик чистым от соляной корки.",
  "help.sensor.conductivity":
    "Электропроводность воды (µS/cm).\n\n«Сырой» сигнал для солёности. Полезен, если ppt/SG вдруг врут из‑за загрязнения зонда или компенсации температуры.",
  "help.sensor.sg":
    "Удельный вес (SG), оценка из солёности.\n\nЧастая цель рифа ~1.025–1.026 при ~25°C. Выберите один стандарт (ppt или SG) и не путайте пересчёты.",
  "help.sensor.orp":
    "ORP / редокс в mV.\n\nГрубый показатель окислительного потенциала. Полезен с озоном или при сильных органических скачках — не единственная метрика «здоровья».\n\nВ хобби часто ориентир ~250–450 mV.",
  "help.sensor.water_level":
    "Непрерывный уровень воды в сампе (%).\n\nДля трендов и контроля автодолива. Резкое падение — испарение, останов возвратки или протечка.",
  "help.sensor.float_low":
    "Дискретный поплавок LOW в сампе.\n\nКогда ON — автодолив может доливать (если прошли остальные проверки). Надёжнее, чем один только % для автоматики.",
  "help.sensor.float_high":
    "Дискретный поплавок HIGH в сампе.\n\nКогда ON — автодолив блокируется, чтобы не было перелива. Любой HIGH считайте срочным, пока не убедитесь, что самп в порядке.",
  "help.sensor.ato_reservoir":
    "Уровень канистры пресной воды (RO/DI) для долива.\n\nЕсли пусто — испарение не компенсируется, солёность растёт. Доливайте до порога тревоги.",
  "help.sensor.leak":
    "Датчик протечки на полу / в тумбе.\n\nПри срабатывании — emergency: стоп возвратки/автодолива/дозатора/нагревателя. Уберите воду, высушите датчик, затем Normal для снятия фиксации.",
  "help.sensor.air_temp":
    "Температура воздуха в комнате у системы.\n\nПомогает понять нагрузку на нагрев/охлаждение воды. Жаркая комната повышает риск летнего перегрева.",
  "help.sensor.air_humidity":
    "Относительная влажность воздуха.\n\nВысокая влажность у тумбы может говорить о плохой вентиляции или скрытых брызгах/протечке. Также влияет на испарение.",
  "help.sensor.cabinet_temp":
    "Температура внутри тумбы.\n\nТам копятся тепло блоков питания и помп. Слишком жарко — страдает электроника, нужны вентиляторы.",
  "help.sensor.pressure":
    "Атмосферное давление (hPa), обычно с BME280.\n\nДля химии рифа не критично, но полезно как климат-контекст и проверка жив ли сенсор.",
  "help.sensor.return_current":
    "Ток возвратной помпы (A).\n\nРезкое падение к 0 A при включённой розетке часто значит отказ помпы или «сухой» ход. Скачок вверх — заклинивание или умирающие подшипники.",
  "help.sensor.system_power":
    "Оценка суммарной мощности системы (W).\n\nДля учёта энергии и поиска устройств, забытых во включённом состоянии. На железе — токовые клещи / умные розетки.",

  "help.derived.temp_trend":
    "Скорость изменения температуры воды (°C/час).\n\nПлюс = нагрев. Быстрый рост после включения света бывает нормой; рост при залипшем нагревателе — авария.",
  "help.derived.ph_swing":
    "Размах pH с момента запуска хаба (max − min).\n\nБольшой размах — слабая буферность (низкий Alk), сильный фотосинтез или шум зонда.",
  "help.derived.salinity_delta":
    "Разница измеренной солёности и вашей цели.\n\nПлюс = солонее цели (часто испарение / пустой автодолив). Минус = преснее (перелив автодолив или подмена).",
  "help.derived.ato_ml_today":
    "Оценка объёма пресной воды, долитого автодоливом за сутки.\n\nЕсть суточный лимит — защита от залипшего поплавка, который иначе выльет всю канистру.",
  "help.derived.evaporation":
    "Грубая оценка испарения (л/сутки) по работе автодолива.\n\nЗависит от климата, течения и скиммера. Смотрите как тренд, не как лабораторный замер.",
  "help.derived.heater_duty":
    "Сколько минут нагреватель был ON сегодня.\n\nВысокий duty в тёплой комнате может значить залипшее реле или заниженные показания датчика.",
  "help.derived.days_since_wc":
    "Дней с последней записанной подмены.\n\nПо достижении интервала — caution. Откройте Подмена, чтобы спланировать и записать.",
  "help.derived.alk":
    "Alkalinity (dKH) из журнала ручных тестов.\n\nКлючевой параметр для роста кораллов. Часто цель 7–11 dKH — важнее стабильность, чем «идеал».",
  "help.derived.ca":
    "Calcium (ppm) из журнала ручных тестов.\n\nТипичная цель рифа ~400–450 ppm. Движется вместе с Alk при two-part дозировании.",
  "help.derived.mg":
    "Magnesium (ppm) из журнала ручных тестов.\n\nТипичная цель ~1250–1400 ppm. Низкий Mg мешает держать Ca/Alk.",
  "help.derived.no3":
    "Нитрат (ppm) из журнала тестов.\n\nСмотрите тренд, а не одну точку.",
  "help.derived.po4":
    "Фосфат (ppm) из журнала тестов.\n\nЧасто вместе с NO₃.",
  "help.derived.drift_alk":
    "Недельное изменение alkalinity по замерам.",
  "help.derived.drift_ca":
    "Недельное изменение calcium по журналу тестов.",
  "help.derived.drift_mg":
    "Недельное изменение magnesium по журналу тестов.",
  "help.derived.drift_no3":
    "Недельное изменение nitrate по журналу тестов.",
  "help.derived.drift_po4":
    "Недельное изменение phosphate по журналу тестов.",
  "help.derived.kwh_day":
    "Оценка суточного потребления, если текущие ватты сохранятся.\n\nУдобно сравнивать режимы света и помп со временем.",

  "help.actuator.return_pump":
    "Главная возвратная помпа из сампа в аквариум.\n\nКритична для циркуляции и газообмена. В emergency и части maintenance принудительно OFF.",
  "help.actuator.wavemaker":
    "Помпа течения / wavemaker (например Jebao).\n\nВ Feed ставится на паузу, чтобы корм сразу не уносило в переливы.",
  "help.actuator.skimmer":
    "Протеиновый скиммер.\n\nЧасто с night-off ночью (тише и меньше микропузырей). Подпись auto объясняет, почему ON/OFF.",
  "help.actuator.heater":
    "Нагреватель с гистерезисом вокруг целевой температуры.\n\nБез рабочего датчика и защиты от перегрева не оставляйте без присмотра.",
  "help.actuator.cooler":
    "Вентиляторы или чиллер.\n\nВключается, когда вода выше уставки cooler. Важно в жару.",
  "help.actuator.ato":
    "Автодолив пресной воды — компенсация испарения.\n\nКонтролируется поплавками, уровнем канистры и суточным лимитом мл. Пауза в Feed / Maintenance / Emergency.",
  "help.actuator.doser":
    "Перистальтический дозатор (например Jebao MD) для Alk/Ca/Mg.\n\nХаб ведёт суточное расписание, паузы между каналами и остаток бутылок — даже на mock/Jebao.",
  "help.actuator.lights":
    "Свет в стиле Radion через BLE mock.\n\nHub ведёт сцены: schedule, feed dim, moon, emergency dim. Полный spectrum editor Mobius — позже.",

  "help.device.lights.driver":
    "radion_ble / mock — Radion bridge. schedule — только photoperiod без BLE-состояния.",
  "help.device.lights.model":
    "Модель светильника для UI (XR15 / XR30 / G5 / G6). На mock пока не влияет.",
  "help.device.lights.ble":
    "Bluetooth-адрес. Mock принимает любую строку; реальный BLE позже на Pi.",
  "help.device.lights.on":
    "Локальное время начала дневной интенсивности.",
  "help.device.lights.off":
    "Конец дневного окна. После него может включиться луна.",
  "help.device.lights.intensity":
    "Дневная интенсивность % в сцене schedule.",
  "help.device.lights.feed_dim":
    "Интенсивность % в режиме Feed (если включён dim в feed).",
  "help.device.lights.apply_feed_dim":
    "В Feed mode димить до Feed dim %. Если выкл — остаётся schedule/moon.",
  "help.device.lights.emergency_dim":
    "Интенсивность в Emergency (0 = полностью выкл).",
  "help.device.lights.emergency_off":
    "В Emergency применять emergency dim %. Если выкл — свет по schedule.",
  "help.device.lights.moon":
    "После lights-off держать низкую «луну» вместо полного выключения.",
  "help.device.lights.moon_pct":
    "Интенсивность луны вне photoperiod.",

  "help.mode.feed":
    "Feed: пауза волны и автодолива. Пресеты Quick/Normal/Long, +5 мин, «Корм брошен» или досрочный выход.",
  "help.mode.maintenance":
    "Maintenance: пауза помп/автодолива/дозатора/нагревателя для безопасной работы руками в сампе или аквариуме.",
  "help.mode.normal":
    "Normal: сбрасывает Feed/Maintenance и снимает Emergency после устранения причины (например, высушили датчик протечки).",

  "help.field.hero_title":
    "Короткий заголовок под брендом OceaniqHub на дашборде (имя/ник аквариума).",
  "help.field.tank_volume":
    "Объём системы в литрах. Используется в текстах и позже в расчётах дозирования.",
  "help.field.aquarium_description":
    "Свободное описание аквариума в hero на дашборде.",
  "help.field.system_description":
    "Свободное описание системы OceaniqHub / оборудования под описанием аквариума.",
  "help.field.target_temp":
    "Целевая температура воды. Нагреватель работает с гистерезисом вокруг этого значения.",
  "help.field.hysteresis":
    "Мёртвая зона нагревателя (°C). Пример: цель 25.5 и гистерезис 0.3 → греть ниже 25.2, стоп выше 25.8. Убирает дребезг реле.",
  "help.field.cooler_above":
    "Температура воды, при/выше которой включается cooler/вентиляторы.",
  "help.field.target_salinity":
    "Целевая солёность (ppt) для метрики «vs цель» и будущей логики автодолива/подсолки.",
  "help.field.lights_on":
    "Локальное время включения света (начало photoperiod).",
  "help.field.lights_off":
    "Локальное время выключения света (конец photoperiod).",
  "help.field.ato_daily":
    "Жёсткий суточный лимит объёма автодолива (ml). Защита от залипшего поплавка.",
  "help.field.feed_duration":
    "Длительность пресета Normal (минуты). Quick=5, Long=30. По таймеру помпы/автодолив возвращаются сами.",
  "help.field.alk":
    "Последний Alk (dKH). Полная история — на странице Тесты.",
  "help.field.ca":
    "Последний Ca (ppm). Лучше писать через Тесты, чтобы тренды были точными.",
  "help.field.mg":
    "Последний Mg (ppm). Лучше писать через Тесты, чтобы тренды были точными.",
  "help.field.no3":
    "Последний NO₃ (ppm). Override в Настройках не создаёт запись в журнале.",
  "help.field.po4":
    "Последний PO₄ (ppm). Override в Настройках не создаёт запись в журнале.",
  "help.field.last_wc":
    "Дата последней подмены. Лучше писать через страницу Подмена — так останется история.",
  "help.field.wc_interval":
    "Через сколько дней Caution-напоминание о подмене.",
  "help.field.wc_pct":
    "Обычный % подмены — default для калькулятора.",
  "help.field.salt_g_per_l":
    "Граммы соли на литр новой воды (зависит от бренда; ~35 г/л — частая отправная точка при 35 ppt).",

  "help.probe.interval":
    "Как часто калибровать зонд (дни). Просрочка даёт Caution-аларм.",
  "help.probe.life":
    "Ожидаемый срок службы в днях с даты установки. После — аларм старения.",
  "help.probe.installed_on":
    "Когда зонд поставили в работу. Только для учёта старения.",
  "help.probe.notes":
    "Заметки о состоянии (бренд, серийник, буферы, дрейф).",

  "help.device.ato.max_run":
    "Жёсткий лимит непрерывной работы автодолива за цикл. После — cooldown.",
  "help.device.ato.cooldown":
    "Секунды паузы после цикла или срабатывания max-run.",
  "help.device.ato.daily":
    "Суточный лимит объёма (мл). Защита от залипшего поплавка.",
  "help.device.ato.rate":
    "Расход помпы (мл/мин) для учёта объёма.",
  "help.device.ato.res_alarm":
    "Ниже этого % канистры долива автодолив блокируется.",
  "help.device.ato.res_cap":
    "Полный объём канистры (л). Для литров и оценки дней запаса.",
  "help.device.ato.sal_lock":
    "Если вкл — рост соли при доливе блокирует автодолив до восстановления или Clear.",
  "help.device.ato.sal_rise":
    "Порог роста ppt от baseline цикла для sal lock.",

  "help.device.doser.delay":
    "Пауза в секундах после канала перед стартом следующего в очереди.",
  "help.device.doser.prime":
    "Объём prime (мл) для заполнения шлангов — для оператора; хаб пока не гоняет сам.",
  "help.device.doser.pause_maint":
    "Если вкл — дозирование на паузе в режиме Maintenance.",
  "help.device.doser.pause_emerg":
    "Если вкл — дозирование на паузе в Emergency.",
  "help.device.doser.ch_name":
    "Имя канала (Alk / Ca / Mg).",
  "help.device.doser.ml_day":
    "мл/сутки на канал. Делится поровну между временами доз.",
  "help.device.doser.ml_min":
    "Скорость помпы (мл/мин). Длительность импульса в mock-планировщике.",
  "help.device.doser.bottle":
    "Полный объём бутылки (мл). Refill ставит remaining сюда.",
  "help.device.doser.remaining":
    "Остаток реагента (мл). Списывается после дозы; низкий → Caution.",
  "help.device.doser.calib":
    "Множитель калибровки на размер дозы (1.0 = номинал).",
  "help.device.doser.times":
    "Локальные слоты HH:MM. Суточный объём делится между ними.",

  "help.device.skimmer.night_off":
    "Выключать скиммер ночью — меньше шума и микропузырей.",
  "help.device.skimmer.night_start":
    "Локальное время начала night-off (скиммер стоп, если Night off вкл).",
  "help.device.skimmer.night_end":
    "Локальное время конца night-off — скиммер снова может работать.",
  "help.device.skimmer.air":
    "Целевой % воздушного клапана для mock / будущих драйверов. Авто-подстройки пены нет.",
  "help.device.skimmer.cup_days":
    "Интервал чистки стакана (дни). Caution, когда интервал превышен.",
  "help.device.skimmer.last_clean":
    "Дата последней чистки. Кнопка «Почистил стакан» сбрасывает на сегодня.",
  "help.device.skimmer.cup_level":
    "Ваша оценка заполнения стакана (0–100%). Не датчик — на глаз.",
  "help.device.skimmer.cup_alarm":
    "Caution, когда уровень % достигает этого порога.",

  "help.derived.skimmer_cup_days":
    "Дней с последней чистки стакана. В подсказке — интервал и оценка уровня.",

  "help.derived.ato_reservoir_l":
    "Остаток пресной = ёмкость канистры × % уровня.",
  "help.derived.ato_days_remaining":
    "Грубые дни запаса при сегодняшнем темпе испарения.",

  "help.cloud.enabled":
    "Если вкл — журнал/алармы/конфиг уходят в очередь Oceaniq Cloud. Управление аквариумом остаётся локальным.",
  "help.cloud.base_url":
    "HTTPS база Go API облака (без / в конце). Пример: https://cloud.example.com",
  "help.cloud.tank_id":
    "Стабильный id аквариума в облаке (multi-tank). Выдаётся при enroll хаба.",
  "help.cloud.device_token":
    "Bearer-токен устройства. Хранится в CLOUD_DEVICE_TOKEN — после сохранения полный текст не показывается.",
  "help.cloud.verify_tls":
    "Отклонять невалидные TLS-сертификаты. Выключайте только для lab HTTP с CLOUD_ALLOW_INSECURE.",
  "help.cloud.sd_mode":
    "always = как на Mac/dev. essential_offline = писать tank/devices/probes на SD только без облака. memory = никогда не писать SD.",
  "help.cloud.sync_journal": "Отправлять события журнала в outbox облака.",
  "help.cloud.sync_alarms": "Отправлять историю алармов в облако.",
  "help.cloud.sync_config": "Отправлять снимки JSON-конфига при изменениях.",
  "help.cloud.sync_sensors": "Опциональные сэмплы датчиков (по умолчанию выкл — большой объём).",
  "help.ha.enabled":
    "Подключение к MQTT-брокеру и публикация discovery + state для Home Assistant. Хранится в config/ha.json (первый запуск копирует MQTT_* из .env).",
  "help.ha.host": "Хост или IP брокера (Mosquitto / MQTT add-on в HA).",
  "help.ha.port": "Обычно 1883.",
  "help.ha.username": "Опциональный логин MQTT.",
  "help.ha.password": "Опциональный пароль — только запись; пустое поле не меняет текущий.",
  "help.ha.topic_prefix": "Топики состояния под {prefix}/… (по умолчанию oceaniqhub).",
  "help.ha.discovery_prefix": "Корень MQTT discovery HA (по умолчанию homeassistant).",
  "help.ha.sync_sensors": "Публиковать показания датчиков с discovery.",
  "help.ha.sync_actuators": "Публиковать актуаторы как MQTT switches.",
  "help.ha.sync_derived": "Публиковать числовые производные метрики.",
  "help.ha.sync_mode": "Публиковать режим (normal / feed / maintenance / …).",
  "help.ha.sync_alarms":
    "Сводка по алармам и отдельный binary_sensor на каждый (ON, пока активен).",
  "help.ha.sync_alarm_events":
    "Дополнительно публиковать каждое событие аларма в oceaniqhub/alarms/event.",
  "help.ha.alarm_priorities":
    "Приоритеты через запятую: E,A,W,C. Например E,A — только emergency и alarm.",
};
