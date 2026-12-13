"""Sky dome, sun, moon, stars, clouds and the light and fog that follow the time of day."""
import math

from panda3d.core import BitMask32, LVecBase3f, LVecBase4f, OmniBoundingVolume

from . import config as cfg
from .mathutil import lerp, smoothstep
from .meshgen import Mesh, icosphere
from .stats import NIGHT, SWAMP_FOG, WEATHER

SUNRISE = 6.0
SUNSET = 20.0
MOONRISE = 18.0
MOONSET = 8.0
START_HOUR = 16.5


def _dir(azimuth, elevation):
    """Unit vector for a compass azimuth (0 = north, 90 = east) and an elevation."""
    az = math.radians(azimuth)
    el = math.radians(elevation)
    return LVecBase3f(math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el))


def _mix3(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def _grey(c, t, k=1.0):
    """A colour turned greyer by t (0 .. 1), its brightness scaled by k."""
    g = (c[0] + c[1] + c[2]) / 3.0
    return ((c[0] + (g - c[0]) * t) * k, (c[1] + (g - c[1]) * t) * k, (c[2] + (g - c[2]) * t) * k)


def sun_position(hour):
    """(azimuth, elevation) of the sun; the elevation is negative at night."""
    day = SUNSET - SUNRISE
    if SUNRISE <= hour <= SUNSET:
        t = (hour - SUNRISE) / day
        return 90.0 + 180.0 * t, 62.0 * math.sin(math.pi * t)
    t = ((hour - SUNSET) % 24.0) / (24.0 - day)
    return (270.0 + 180.0 * t) % 360.0, -42.0 * math.sin(math.pi * t)


def moon_position(hour):
    up = (MOONSET - MOONRISE) % 24.0
    t = ((hour - MOONRISE) % 24.0) / up
    if t <= 1.0:
        return 90.0 + 180.0 * t, 50.0 * math.sin(math.pi * t)
    t = (t - 1.0) * up / (24.0 - up)
    return (270.0 + 180.0 * t) % 360.0, -40.0 * math.sin(math.pi * t)


def time_name(hour):
    h = hour % 24.0
    for limit, name in ((4.5, "Night"), (6.5, "Dawn"), (11.0, "Morning"), (13.5, "Midday"), (17.5, "Afternoon"),
                        (19.5, "Evening"), (21.0, "Dusk"), (24.1, "Night")):
        if h < limit:
            return name
    return "Night"


def clock_text(hour):
    h = hour % 24.0
    return "%02d:%02d" % (int(h), int((h - int(h)) * 60.0))


class Sky:
    # colours of full day and of deep night; dawn and dusk are blended in between
    SUN_DAY = (3.30, 3.02, 2.52)
    SUN_LOW = (3.50, 1.75, 0.80)
    MOON = (0.30, 0.39, 0.60)
    AMB_SKY_DAY = (0.40, 0.52, 0.74)
    AMB_SKY_NIGHT = (0.050, 0.072, 0.140)
    AMB_GROUND_DAY = (0.22, 0.20, 0.14)
    AMB_GROUND_NIGHT = (0.020, 0.025, 0.040)
    ZENITH_DAY = (0.13, 0.30, 0.72)
    ZENITH_NIGHT = (0.006, 0.011, 0.034)
    HORIZON_DAY = (0.56, 0.70, 0.88)
    HORIZON_NIGHT = (0.022, 0.036, 0.075)
    HORIZON_DUSK = (0.78, 0.44, 0.24)
    WATER_FOG_COLOR = (0.03, 0.14, 0.15)
    WATER_FOG_DENSITY = 0.16
    EXPOSURE_DAY = 0.62
    CLOUD_TILE = 1500.0
    CLOUD_COVERAGE = 0.50
    CLOUD_SPEED = (0.0055, 0.0030)      # tiles per second
    WIND = (0.085, 0.045)

    def __init__(self, gfx):
        self.gfx = gfx
        self.hour = START_HOUR
        self.day = 0                            # days gone by since the game began (see pass_hours)
        self.sun_dir = _dir(225.0, 44.0)        # direction to the main light (sun by day, moon by night)
        self.daylight = 1.0                     # 0 night .. 1 day
        self.cloud_offset = [0.13, 0.41]
        self.time = 0.0
        self.underwater = False
        self.fog = (0.52, 0.66, 0.84, 0.0025)
        self.sight = 276.0
        self.rain = 0.0                         # how hard it rains (0 .. 1, weather.py): a duller, greyer sky
        self.mist = 0.0                         # the swamp's mist about the eye (0 .. 1, swamp.SwampFog)

        v, f = icosphere(3)
        mesh = Mesh()
        mesh.add(v, v, None, f[:, ::-1])
        self.node = gfx.render.attachNewNode(mesh.to_node("sky"))
        self.node.setScale(900.0)
        self.node.setShader(gfx.shaders.get("sky"))
        self.node.setBin("background", 0)
        self.node.setDepthWrite(False)
        self.node.setDepthTest(False)
        self.node.setTwoSided(True)
        self.node.hide(BitMask32(cfg.MASK_SHADOW))
        self.node.node().setBounds(OmniBoundingVolume())
        self.node.node().setFinal(True)
        g = self.gfx
        g.set_input("u_wind", LVecBase4f(self.WIND[0], self.WIND[1], 0.0, 0.0))
        g.set_input("u_time", 0.0)
        self.apply()
        self._apply_clouds()

    # ------------------------------------------------------------------ time of day
    def set_hour(self, hour):
        self.hour = hour % 24.0
        self.apply()

    def pass_hours(self, hours):
        """Let so many hours go by at once (a sleep, a journey): the day is counted on."""
        total = self.day * 24.0 + self.hour + hours
        self.day = int(total // 24.0)
        self.set_hour(total - self.day * 24.0)

    def total_hours(self):
        """Hours since the game began (for what takes days)."""
        return self.day * 24.0 + self.hour

    def is_night(self):
        return self.daylight < 0.35

    def advance(self, dt):
        """Let the time of day run. The setting is the length of a whole day in minutes;
        the hours of darkness pass twice as fast."""
        minutes = self.gfx.settings["day_length"]
        if minutes <= 0 or dt <= 0.0:
            return
        rate = 24.0 / (minutes * 60.0)
        if self.daylight < 0.5:
            rate *= 2.0
        h = self.hour + dt * rate
        if h >= 24.0:
            self.day += 1
        self.hour = h % 24.0
        self.apply()

    def apply(self):
        """Work out every light and sky colour for the current hour."""
        g = self.gfx
        sun_az, sun_el = sun_position(self.hour)
        moon_az, moon_el = moon_position(self.hour)
        day = smoothstep(-6.0, 6.0, sun_el)
        dusk = math.exp(-(sun_el / 9.0) ** 2)
        self.daylight = day
        # how much the moon lights the land: 0 by day or while it is down, 1 at night under a high moon
        self.moonlight = smoothstep(0.0, 12.0, moon_el) * smoothstep(0.5, 0.05, day)

        if sun_el > -1.0:
            # a low sun is hidden by the mountains around the valley: its light comes in slowly
            k = smoothstep(-1.0, 15.0, sun_el)
            col = _mix3(self.SUN_LOW, self.SUN_DAY, smoothstep(2.0, 30.0, sun_el))
            self.sun_dir = _dir(sun_az, max(sun_el, 8.0))
        else:
            k = smoothstep(-1.0, -9.0, sun_el) * smoothstep(0.0, 12.0, moon_el)
            col = self.MOON
            self.sun_dir = _dir(moon_az, max(moon_el, 10.0))
        rain = self.rain
        k *= 1.0 - WEATHER["sky_dim"] * rain                  # the rain clouds take the sun's light away
        grey = WEATHER["sky_grey"] * rain
        g.set_input("u_sun_dir", self.sun_dir)
        g.set_input("u_sun_color", LVecBase3f(col[0] * k, col[1] * k, col[2] * k))

        amb = _mix3(self.AMB_SKY_NIGHT, self.AMB_SKY_DAY, day)
        amb = _grey((amb[0] + 0.09 * dusk, amb[1] + 0.045 * dusk, amb[2] + 0.04 * dusk), grey * 0.6, 1.0 - 0.22 * rain)
        g.set_input("u_amb_sky", LVecBase3f(*amb))
        g.set_input("u_amb_ground", LVecBase3f(*_mix3(self.AMB_GROUND_NIGHT, self.AMB_GROUND_DAY, day)))
        g.set_input("u_sky_zenith", LVecBase3f(*_grey(_mix3(self.ZENITH_NIGHT, self.ZENITH_DAY, day), grey, 1.0 - 0.35 * rain)))
        hor = _mix3(self.HORIZON_NIGHT, self.HORIZON_DAY, day)
        hor = _mix3(hor, self.HORIZON_DUSK, dusk * 0.45 * smoothstep(-12.0, -2.0, sun_el) * (1.0 - rain))
        hor = _grey(hor, grey, 1.0 - 0.25 * rain)
        g.set_input("u_sky_horizon", LVecBase3f(*hor))
        # the night swallows the distance: the darker it is (no moon), the nearer
        night = (1.0 - day) ** 2
        moon = smoothstep(0.0, 14.0, moon_el)
        dark = lerp(NIGHT["fog"], NIGHT["fog_moon"], moon)
        tone = lerp(1.0, NIGHT["fog_tone"], night)
        self.fog = (hor[0] * 0.93 * tone, hor[1] * 0.94 * tone, hor[2] * 0.955 * tone,
                    lerp(0.0025 + 0.0008 * dusk, dark, night) * (1.0 + WEATHER["fog"] * rain))
        self.sight = 0.69 / self.fog[3]         # metres at which half of what is there is still seen
        g.set_input("u_exposure", lerp(NIGHT["exposure"], self.EXPOSURE_DAY, day))

        sd = _dir(sun_az, sun_el)
        md = _dir(moon_az, moon_el)
        g.set_input("u_sunpos", LVecBase4f(sd[0], sd[1], sd[2], smoothstep(-3.0, 0.5, sun_el)))
        g.set_input("u_moonpos", LVecBase4f(md[0], md[1], md[2],
                                            smoothstep(-2.0, 4.0, moon_el) * (0.22 + 0.78 * (1.0 - day))))
        g.set_input("u_skyfx", LVecBase4f(1.0 - day, dusk * smoothstep(-14.0, -3.0, sun_el), 0.0, 0.0))
        self._apply_fog()

    def _apply_fog(self):
        g = self.gfx
        if self.underwater:
            c = self.WATER_FOG_COLOR
            k = 0.25 + 0.75 * self.daylight
            g.set_input("u_fog", LVecBase4f(c[0] * k, c[1] * k, c[2] * k, self.WATER_FOG_DENSITY))
        elif self.mist > 0.0:
            # in the swamp's mist the distance is paler, greyer and nearer
            r, gr, b, density = self.fog
            c = _grey((r, gr, b), 0.5 * self.mist, 1.0 + 0.12 * self.mist)
            g.set_input("u_fog", LVecBase4f(c[0], c[1], c[2], density * (1.0 + SWAMP_FOG["scene"] * self.mist)))
        else:
            g.set_input("u_fog", LVecBase4f(*self.fog))
        g.set_input("u_water", LVecBase4f(cfg.WATER_LEVEL, 1.0 if self.underwater else 0.0, 0.0, 0.0))

    def _apply_clouds(self):
        self.gfx.set_input("u_cloud", LVecBase4f(self.cloud_offset[0], self.cloud_offset[1], 1.0 / self.CLOUD_TILE,
                                                 self.CLOUD_COVERAGE - WEATHER["clouds"] * self.rain))

    def set_rain(self, rain):
        """How hard it rains (weather.py): the light and the sky follow when it changes."""
        if abs(rain - self.rain) > 0.002 or (rain == 0.0) != (self.rain == 0.0):
            self.rain = rain
            self.apply()

    def set_mist(self, mist):
        """How thick the swamp's mist is about the eye (swamp.SwampFog)."""
        if abs(mist - self.mist) > 0.004 or (mist == 0.0) != (self.mist == 0.0):
            self.mist = mist
            self._apply_fog()

    def set_underwater(self, flag):
        if flag != self.underwater:
            self.underwater = flag
            self._apply_fog()

    def update(self, dt, cam_pos):
        self.time += dt
        self.cloud_offset[0] = (self.cloud_offset[0] + self.CLOUD_SPEED[0] * dt) % 1.0
        self.cloud_offset[1] = (self.cloud_offset[1] + self.CLOUD_SPEED[1] * dt) % 1.0
        self._apply_clouds()
        self.gfx.set_input("u_time", self.time)
        self.node.setPos(cam_pos)
