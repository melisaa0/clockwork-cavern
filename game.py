import math

from pgzero.builtins import Actor, Rect, keyboard, keys, music, sounds
from pgzero.screen import Screen

screen: Screen

WIDTH, HEIGHT = 960, 540
TITLE = "Clockwork Cavern"
GROUND_Y = 460

MENU, PLAYING, GAME_OVER, VICTORY = (
    "menu", "playing", "game_over", "victory"
)
game_state = MENU
sound_enabled = True

start_button = Rect(330, 210, 300, 60)
sound_button = Rect(330, 290, 300, 60)
exit_button = Rect(330, 370, 300, 60)
upper_platform = Rect(640, 360, 270, 20)


class AnimatedActor:
    def __init__(self, image_name, position):
        self.actor = Actor(image_name, midbottom=position)
        self.frame_index = 0
        self.animation_timer = 0

    def set_image(self, image_name):
        position = self.actor.midbottom
        self.actor.image = image_name
        self.actor.midbottom = position

    def animate(self, frames, speed=10):
        self.animation_timer += 1
        if self.animation_timer < speed:
            return
        self.animation_timer = 0
        self.frame_index = (self.frame_index + 1) % len(frames)
        self.set_image(frames[self.frame_index])

    def draw(self):
        self.actor.draw()


class Player(AnimatedActor):
    def __init__(self):
        self.idle_frames = ("player_idle_1", "player_idle_2")
        self.run_frames = ("player_run_1", "player_run_2")
        self.jump_frame = "player_jump"
        super().__init__(self.idle_frames[0], (120, GROUND_Y))
        self.move_speed = 5
        self.gravity = 0.7
        self.jump_power = -14
        self.reset()

    def reset(self):
        self.actor.midbottom = (120, GROUND_Y)
        self.actor.image = self.idle_frames[0]
        self.frame_index = self.animation_timer = 0
        self.velocity_y = 0
        self.is_moving = False
        self.is_on_ground = True
        self.health, self.score = 3, 0
        self.damage_cooldown = 0

    def update(self):
        self.damage_cooldown = max(0, self.damage_cooldown - 1)
        self.move()
        self.apply_gravity()
        self.update_animation()

    def move(self):
        direction = int(keyboard.right or keyboard.d)
        direction -= int(keyboard.left or keyboard.a)
        self.actor.x += direction * self.move_speed
        self.is_moving = direction != 0
        self.actor.left = max(0, self.actor.left)
        self.actor.right = min(WIDTH, self.actor.right)

    def jump(self):
        if not self.is_on_ground:
            return False
        self.velocity_y = self.jump_power
        self.is_on_ground = False
        return True

    def apply_gravity(self):
        previous_bottom = self.actor.bottom
        self.velocity_y += self.gravity
        self.actor.y += self.velocity_y
        self.is_on_ground = False

        on_platform = (
            self.velocity_y >= 0
            and previous_bottom <= upper_platform.top
            and self.actor.bottom >= upper_platform.top
            and self.actor.right > upper_platform.left
            and self.actor.left < upper_platform.right
        )
        if on_platform:
            self.land(upper_platform.top)
        elif self.actor.bottom >= GROUND_Y:
            self.land(GROUND_Y)

    def land(self, surface_y):
        self.actor.bottom = surface_y
        self.velocity_y = 0
        self.is_on_ground = True

    def update_animation(self):
        if not self.is_on_ground:
            self.set_image(self.jump_frame)
            return
        frames = self.run_frames if self.is_moving else self.idle_frames
        self.animate(frames)

    def take_damage(self):
        if self.damage_cooldown or self.health <= 0:
            return False
        self.health -= 1
        self.damage_cooldown = 60
        return True

    def draw(self):
        visible = not self.damage_cooldown
        visible |= (self.damage_cooldown // 5) % 2 == 0
        if visible:
            self.actor.draw()


class Enemy(AnimatedActor):
    def __init__(
        self, move_frames, idle_frames, position,
        limits, speed, vertical_range=0
    ):
        self.move_frames = move_frames
        self.idle_frames = idle_frames
        self.start_position = position
        super().__init__(move_frames[0], position)
        self.left_limit, self.right_limit = limits
        self.speed = speed
        self.vertical_range = vertical_range
        self.reset()

    def reset(self):
        self.actor.midbottom = self.start_position
        self.actor.image = self.move_frames[0]
        self.frame_index = self.animation_timer = 0
        self.direction = 1
        self.base_y = self.actor.y
        self.float_timer = 0
        self.idle_timer = 0
        self.is_moving = True

    def update(self):
        if self.idle_timer:
            self.idle_timer -= 1
            self.is_moving = False
        else:
            self.is_moving = True
            self.actor.x += self.speed * self.direction
            self.check_limits()

        if self.vertical_range:
            self.float_timer += 0.05
            self.actor.y = (
                self.base_y
                + math.sin(self.float_timer) * self.vertical_range
            )

        frames = self.move_frames if self.is_moving else self.idle_frames
        self.animate(frames)

    def check_limits(self):
        if self.actor.left <= self.left_limit:
            self.actor.left = self.left_limit
            self.direction = 1
            self.idle_timer = 35
        elif self.actor.right >= self.right_limit:
            self.actor.right = self.right_limit
            self.direction = -1
            self.idle_timer = 35


class EnergyCore:
    def __init__(self, position):
        self.position = position
        self.radius = 14
        self.reset()

    def reset(self):
        self.x, self.y = self.position
        self.is_collected = False
        self.pulse_timer = 0

    def update(self):
        if not self.is_collected:
            self.pulse_timer += 0.08

    def collect(self, player):
        if self.is_collected:
            return False
        hitbox = Rect(
            self.x - self.radius, self.y - self.radius,
            self.radius * 2, self.radius * 2
        )
        if not player.actor.colliderect(hitbox):
            return False
        self.is_collected = True
        player.score += 1
        return True

    def draw(self):
        if self.is_collected:
            return
        pulse = int(math.sin(self.pulse_timer) * 3)
        center = (self.x, self.y)
        screen.draw.filled_circle(
            center, self.radius + 5 + pulse, (80, 190, 255)
        )
        screen.draw.filled_circle(
            center, self.radius, (220, 250, 255)
        )


player = Player()
enemies = [
    Enemy(
        ("gear_walk_1", "gear_walk_2"),
        ("gear_idle_1", "gear_idle_2"),
        (480, GROUND_Y), (360, 620), 2
    ),
    Enemy(
        ("bat_fly_1", "bat_fly_2"),
        ("bat_idle_1", "bat_idle_2"),
        (760, 325), (650, 900), 3, 18
    ),
]
energy_cores = [
    EnergyCore((260, 425)),
    EnergyCore((560, 425)),
    EnergyCore((825, 305)),
]
TOTAL_CORES = len(energy_cores)


def play_sound(name):
    if sound_enabled:
        try:
            getattr(sounds, name).play()
        except Exception:
            pass


def start_music():
    if sound_enabled:
        try:
            music.set_volume(0.35)
            music.play("background")
        except Exception:
            pass


def stop_music():
    try:
        music.stop()
    except Exception:
        pass


def start_game():
    global game_state
    player.reset()
    for enemy in enemies:
        enemy.reset()
    for core in energy_cores:
        core.reset()
    game_state = PLAYING
    start_music()


def check_enemy_collisions():
    for enemy in enemies:
        if not player.actor.colliderect(enemy.actor):
            continue
        if not player.take_damage():
            continue
        play_sound("hit")
        direction = -1 if player.actor.x < enemy.actor.x else 1
        player.actor.x += direction * 45
        player.actor.left = max(0, player.actor.left)
        player.actor.right = min(WIDTH, player.actor.right)


def update():
    global game_state
    if game_state != PLAYING:
        return

    player.update()
    for enemy in enemies:
        enemy.update()
    for core in energy_cores:
        core.update()
        if core.collect(player):
            play_sound("collect")

    check_enemy_collisions()

    if player.health <= 0:
        game_state = GAME_OVER
        stop_music()
        play_sound("game_over")
    elif player.score == TOTAL_CORES:
        game_state = VICTORY
        stop_music()
        play_sound("victory")


def draw():
    screen.clear()
    if game_state == MENU:
        draw_menu()
    elif game_state == PLAYING:
        draw_game()
    elif game_state == GAME_OVER:
        draw_end_screen(
            "GAME OVER", "Press ENTER to try again", (65, 25, 30)
        )
    else:
        draw_end_screen(
            "YOU ESCAPED!", "Press ENTER to play again", (30, 80, 60)
        )


def draw_menu():
    screen.fill((25, 29, 45))
    draw_centered("CLOCKWORK CAVERN", 100, 60)
    draw_centered(
        "Collect the energy cores and escape",
        155, 27, "lightgray"
    )

    buttons = (
        (start_button, (55, 125, 90), "START GAME"),
        (
            sound_button, (65, 90, 145),
            "SOUND: ON" if sound_enabled else "SOUND: OFF"
        ),
        (exit_button, (145, 65, 65), "EXIT"),
    )
    for button, color, text in buttons:
        screen.draw.filled_rect(button, color)
        screen.draw.text(
            text, center=button.center, fontsize=32, color="white"
        )


def draw_game():
    screen.fill((68, 100, 130))
    ground = Rect(0, GROUND_Y, WIDTH, HEIGHT - GROUND_Y)
    screen.draw.filled_rect(ground, (65, 80, 70))
    screen.draw.filled_rect(upper_platform, (105, 95, 75))
    screen.draw.line(
        upper_platform.topleft,
        upper_platform.topright,
        (190, 175, 120)
    )

    for core in energy_cores:
        core.draw()
    player.draw()
    for enemy in enemies:
        enemy.draw()

    screen.draw.text(
        f"HEALTH: {player.health}",
        topleft=(20, 20), fontsize=30, color="white"
    )
    screen.draw.text(
        f"ENERGY: {player.score}/{TOTAL_CORES}",
        topleft=(20, 55), fontsize=30, color="white"
    )

    for text, y_position in (
        ("ARROW KEYS / A-D: MOVE", 20),
        ("SPACE: JUMP", 50),
        ("ESC: MENU", 80),
    ):
        screen.draw.text(
            text,
            topright=(WIDTH - 20, y_position),
            fontsize=23,
            color="white"
        )



def draw_centered(text, y_position, size, color="white"):
    screen.draw.text(
        text,
        center=(WIDTH // 2, y_position),
        fontsize=size,
        color=color
    )


def draw_end_screen(title, restart_text, background):
    screen.fill(background)
    draw_centered(title, 200, 68)
    draw_centered(restart_text, 300, 29)
    draw_centered("Press ESC for menu", 355, 25, "lightgray")


def on_mouse_down(pos):
    global game_state, sound_enabled
    if game_state != MENU:
        return

    if start_button.collidepoint(pos):
        play_sound("menu_click")
        start_game()
    elif sound_button.collidepoint(pos):
        if sound_enabled:
            play_sound("menu_click")
            sound_enabled = False
            stop_music()
        else:
            sound_enabled = True
            start_music()
            play_sound("menu_click")
    elif exit_button.collidepoint(pos):
        play_sound("menu_click")
        raise SystemExit


def on_key_down(key):
    global game_state
    if key == keys.ESCAPE:
        game_state = MENU
        start_music()
    elif key == keys.SPACE and game_state == PLAYING:
        if player.jump():
            play_sound("jump")
    elif key == keys.RETURN and game_state in (GAME_OVER, VICTORY):
        play_sound("menu_click")
        start_game()


start_music()