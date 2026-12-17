from sys import path as syspath
syspath.insert(0, '/Games/CatsEmblem')

print("GameState.py loaded")
from Shared import clear_cache, clear_tile_cache, fetch_level, Cat, Dialog, Menu, Position, Stats, WeaponExp, classEnum, itemDict, get_cat, checkClearMem, get_party_death_dialog, generate_enemy
import Menus
from MapData import canWalkOn

_save_data = None

def get_save_data():
    global _save_data
    if _save_data is None:
        import thumbySaves as thumbySaveData
        thumbySaveData.saveData.setName("CatsEmblem")
        _save_data = thumbySaveData.saveData
    return _save_data

# --- CONSTANTS ---
SCREEN_TILES_X = 9
SCREEN_TILES_Y = 5

class GameState:
    def __init__(
            self,
            level=None,
            party=None,
            state='title',
        ):
        self.bank = 0
        self.party = party if party else []
        self.summons = []
        self.selectedCatId: str | None = None
        self.load_level(level)
        self.player_turn = True
        self.cached_domain = None 
        self.combat_log = []
        self.dialog: list[Dialog] = []
        self.state = state
        self.menu = None
        self.lastPos = Position()

    def clear_cache(self):
        clear_cache()
        clear_tile_cache()
        self.cached_domain = None
        self.summons = []
        self.selectedCatId = None
        self.combat_log = []
        self.dialog = []
        self.menu = None
        self.lastPos = Position()
        self.level = None
        self.player_turn = True

    def save_game(self, level_number=None):
        saveData = get_save_data()

        saveData.delItem("gameState-bank")
        saveData.delItem("gameState-level-number")
        saveData.delItem("gameState-party")

        saveData.setItem("gameState-bank", self.bank)
        saveData.setItem("gameState-level-number", level_number if level_number is not None else self.level.number)
        saveData.setItem("gameState-party", [cat.name for cat in self.party])
        for cat in self.party:
            cat.save_state(saveData)
        saveData.save()

    def load_game(self):
        saveData = get_save_data()
        self.bank = saveData.getItem("gameState-bank")
        
        party_names: list[str] = saveData.getItem("gameState-party")
        
        party = []
        for cat_name in party_names:
            cat_stats = saveData.getItem(f"{cat_name}_stats")
            
            cat_items_names = saveData.getItem(f"{cat_name}_items")
            cat_item_durabilities = saveData.getItem(f"{cat_name}_durabilities")
            
            if len(cat_stats) == 21:
                stats = Stats(
                    attack=cat_stats[0],
                    defense=cat_stats[1],
                    max_hp=cat_stats[2],
                    speed=cat_stats[3],
                    luck=cat_stats[4],
                    range=cat_stats[5],
                )
                
                level = cat_stats[6]
                exp = cat_stats[7]
                next_level_exp = cat_stats[8]
                position = Position(cat_stats[9], cat_stats[10])
                
                items = [itemDict[item_name] for item_name in cat_items_names if item_name in itemDict]
                for i, item in enumerate(items):
                    if item.type == 'weapon' and i < len(cat_item_durabilities):
                        item.durability = cat_item_durabilities.pop(0)

                classType = 'pupil'
                for key, value in classEnum.items():
                    if value == cat_stats[11]:
                        classType = key
                        break
                
                weaponExp = WeaponExp(
                    sword=cat_stats[12],
                    repeater=cat_stats[13],
                    longbow=cat_stats[14],
                    bow=cat_stats[15],
                    lightning=cat_stats[16],
                    water=cat_stats[17],
                    earth=cat_stats[18],
                    mace=cat_stats[19],
                    spear=cat_stats[20]
                )
                
                loadedCat = Cat(
                    position=position,
                    name=cat_name,
                    stats=stats,
                    exp=exp,
                    level=level,
                    next_level_exp=next_level_exp,
                    items=items,
                    classType=classType,
                    weaponExp=weaponExp,
                    deathDialog=get_party_death_dialog(cat_name)
                )
                party.append(loadedCat)
        
        self.party = party
        
        checkClearMem("Loading Game State")
        level_number = saveData.getItem("gameState-level-number")
        self.load_level(fetch_level(level_number, self.party))

    def has_saved_game(self):
        saveData = get_save_data()
        return (
            saveData.hasItem("gameState-level-number")
            and saveData.hasItem("gameState-party")
            and saveData.hasItem("gameState-bank")
            and all(
                saveData.hasItem(f"{cat_name}_stats") and saveData.hasItem(f"{cat_name}_items") and saveData.hasItem(f"{cat_name}_durabilities")
                for cat_name in saveData.getItem("gameState-party")
            )
        )

    def load_level(self, level=None):
        self.clear_cache()
        checkClearMem("Loading Level")
        if level is None:
            return
        for i, p in enumerate(self.party):
            p.set_position(level.startingPositions[i])
            p.restore_state()
        level.camera = level.viewport.copy()
        self.dialog = level.intro
        level.intro = []
        self.level = level
        self.update_selector_position(level.startingPositions[0].x, level.startingPositions[0].y)
        checkClearMem("Level Loaded")

    def set_state(self, new_state: str):
        if new_state == 'title':
            self.level = None
        if self.state == 'enemy-turn' and new_state == 'map':
            for unit in self.level.enemies:
                unit.set_exhausted(False)
                unit.set_moved(False)
        elif new_state == 'map':
            self.cancel_cat_select()
        elif new_state == 'enemy-turn':
            for cat in self.party:
                cat.set_exhausted(False)
                cat.set_moved(False)
        self.state = new_state

    def quit_to_title(self):
        from gc import collect
        self.party = []
        self.summons = []
        self.dialog = []
        self.combat_log = []
        self.menu = None
        self.selectedCatId = None
        self.cached_domain = None
        self.player_turn = True
        self.level = None
        self.state = 'title'
        collect()

    def start_game(self):
        checkClearMem("Starting New Game")
        self.party = [get_cat()]
        self.load_level(fetch_level(1, self.party))
        checkClearMem("New Game Started")

    def load_next_level(self):
        n = self.level.number
        if 1 <= n <= 6:
            target, should_save = n + 1, True
        elif n == 7 and len(self.party) == 5:
            target, should_save = 8, True
        elif n == 7 or n == 8:
            target, should_save = 9, True
        elif n == 9:
            target, should_save = n + 1, False
        elif n == 10:
            self.state = 'end'
            return
        else:
            self.state = 'gameover'
            return

        checkClearMem("Before Fetch Next Level")
        if should_save:
            self.save_game(level_number=target)
        self.load_level(fetch_level(target, self.party))

    def add_dialog(self, dialog: 'Dialog'):
        self.dialog.append(dialog)

    def pop_dialog(self):
        clear_cache()
        if self.dialog:
            self.dialog[0].printIndex = 0
            self.dialog.pop(0)

    def select_cat(self, cat: Cat):
        selCat = self.get_selected_cat()
        if selCat:
            selCat.set_selected(False)
            selCat.position = self.lastPos.copy()
        self.lastPos = self.level.selectorPosition.copy()
        cat.set_selected(True)
        self.selectedCatId = cat.id

    def cancel_cat_select(self):
        selCat = self.get_selected_cat()
        if selCat:
            selCat.set_selected(False)
            if not selCat.exhausted and selCat.moved and not selCat.enemy:
                selCat.moved = False
                selCat.position = self.lastPos.copy()
                GameState.update_selector_position(self, self.lastPos.x, self.lastPos.y)
        self.cached_domain = None
        self.selectedCatId = None
        self.lastPos = Position()

    def get_selected_cat(self):
        if not self.selectedCatId:
            return None
        enemies = self.level.enemies if self.level else []
        for c in self.party + self.summons + enemies:
            if c.id == self.selectedCatId:
                return c
        return None

    def find_valid_positions(self, cat: Cat, range_distance: int):
        if not self.level:
            return []
        return self.level.find_valid_positions(cat, range_distance, self.party + self.summons)

    def heal_on_houses(self, units):
        for unit in units:
            if unit.hp >= unit.stats.max_hp:
                continue
            for house in self.level.houses:
                if not house.destroyed and house.position == unit.position:
                    healed = min(2, unit.stats.max_hp - unit.hp)
                    unit.hp += healed
                    self.add_dialog(Dialog(
                        lines=[f"{unit.name} +{healed}hp"],
                        overlay=True,
                        timeout=1
                    ))
                    break

    def end_turn(self):
        selected_cat = self.get_selected_cat()
        if selected_cat:
            selected_cat.set_exhausted(True)
        self.cancel_cat_select()
        if self.summons and (self.state == 'enemy-turn' or (
            self.player_turn and self.state != 'summon-turn' and not self.level.enemies
            and any(unit.enemy for unit in self.summons)
        )):
            for unit in self.summons:
                unit.set_exhausted(False)
                unit.set_moved(False)
            self.exit_menu()
            self.state = 'summon-turn'
            return
        if self.player_turn and not self.level.enemies:
            for cat in self.party:
                cat.set_exhausted(False)
                cat.set_moved(False)
            self.add_dialog(Dialog(
                lines=["Player Turn"],
                overlay=True,
                timeout=1
            ))
            self.exit_menu()
        elif self.player_turn:
            for cat in self.party:
                cat.set_exhausted(False)
                cat.set_moved(False)
            self.player_turn = False
            self.set_state('enemy-turn')
            self.update_selector_position(self.level.enemies[0].position.x, self.level.enemies[0].position.y)
            self.add_dialog(Dialog(
                lines=[" Enemy Turn"],
                overlay=True,
                timeout=1
            ))
        else:
            self.heal_on_houses(self.party)
            for unit in self.level.enemies:
                unit.set_exhausted(False)
                unit.set_moved(False)
            self.player_turn = True
            self.set_state('map')
            self.update_selector_position(self.party[0].position.x, self.party[0].position.y)
            self.add_dialog(Dialog(
                lines=["Player Turn"],
                overlay=True,
                timeout=1
            ))

    def update_selector_position(self, x, y):
        new_x = max(0, min(len(self.level.map[0]) - 1, x))
        new_y = max(0, min(len(self.level.map) - 1, y))
        selCat = self.get_selected_cat()
        if self.state == 'map':
            if selCat and self.cached_domain:
                if (new_x, new_y) not in self.cached_domain:
                    return

            if selCat:
                for blockade in self.level.blockades:
                    if Position(new_x, new_y) in blockade.positions and not blockade.cleared:
                        return

        self.level.selectorPosition.x = new_x
        self.level.selectorPosition.y = new_y

        center_x = SCREEN_TILES_X // 2
        center_y = SCREEN_TILES_Y // 2

        viewport_x = max(0, min(len(self.level.map[0]) - SCREEN_TILES_X, new_x - center_x))
        viewport_y = max(0, min(len(self.level.map) - SCREEN_TILES_Y, new_y - center_y))

        self.level.viewport.x = viewport_x
        self.level.viewport.y = viewport_y

    def units_in_range(self, position: Position, range_distance: int):
        return [u for u in self.party + self.summons + self.level.enemies
                if abs(u.position.x - position.x) + abs(u.position.y - position.y) <= range_distance]

    def cat_is_on_shop(self):
        cat = self.get_selected_cat()
        if not cat:
            return None
        for shop in self.level.shops:
            if cat.position == shop.position:
                return shop
        return None

    def update_bank(self, amount):
        self.bank += amount

    def cat_is_on_house(self):
        cat = self.get_selected_cat()
        if not cat:
            return None
        for house in self.level.houses:
            if cat.position == house.position:
                return house
        return None
    
    def enter_menu(self, menu: Menu):
        self.menu = menu
        self.state = 'menu'

    def exit_menu(self):
        self.menu = None
        self.state = 'map'

    def open_shop_menu(self, shop):
        return self.open_shop_menu(shop)

    def open_item_menu(self, option_index=0):
        checkClearMem("Opening Item Menu")
        return self.open_item_menu(option_index)

    def open_unit_menu(self, option_index=0):
        return self.open_unit_menu(option_index)

    def open_stats(self, unit=None):
        checkClearMem("Opening Stats")
        return self.open_stats(unit)

    def summon_tile_valid(self, cat: Cat, position: Position, tome=None):
        if tome is None:
            tome = cat.items[0] if cat.items else None
        if tome is None or not tome.is_tome():
            return False
        dist = abs(position.x - cat.position.x) + abs(position.y - cat.position.y)
        if dist < 1 or dist > max(tome.get_range()):
            return False
        if not (0 <= position.y < len(self.level.map) and 0 <= position.x < len(self.level.map[0])):
            return False
        if self.is_occupied(position):
            return False
        if tome.name == 'BulTome':
            return True
        if self.level.map[position.y][position.x] not in canWalkOn:
            return False
        return not any(not blockade.cleared and position in blockade.positions
                       for blockade in self.level.blockades)

    def first_summon_tile(self, cat: Cat, tome=None):
        if tome is None:
            tome = cat.items[0]
        reach = max(tome.get_range())
        for d in range(1, reach + 1):
            for dx in range(-d, d + 1):
                for dy in (d - abs(dx), -(d - abs(dx))):
                    pos = Position(cat.position.x + dx, cat.position.y + dy)
                    if self.summon_tile_valid(cat, pos, tome):
                        return pos
        return None

    def summon_unit(self, summoner: Cat, tome, position: Position):
        if tome.name == 'NecTome':
            unit = generate_enemy(max(1, summoner.level - 5), position, name='skele', weapon='Sword',
                                  summon='skeleton', summoner=summoner)
        elif tome.name == 'BulTome':
            unit = generate_enemy(
                1,
                position,
                name='orb',
                weapon='OrbBlast',
                summon='orb',
                summoner=summoner,
                stats=Stats(
                    attack=int(summoner.stats.attack / 2),
                    max_hp=1,
                    defense=0,
                    speed=0,
                    luck=3,
                    range=4
                ))
        else:
            raise ValueError("Unsupported summon tome: " + tome.name)
        self.summons.append(unit)
        if tome.use_weapon():
            summoner.items.remove(tome)
            self.add_dialog(Dialog(lines=[f"{summoner.name}'s", f"{tome.name}", "broke!"], instaText=True))
        summoner.set_exhausted(True)

    def hostile_units(self):
        return self.level.enemies + [unit for unit in self.summons if unit.enemy]

    def is_occupied(self, position: Position):
        return any(cat.position == position for cat in self.party + self.summons + self.level.enemies)

    def get_cat_by_position(self, position: Position):
        for cat in self.party + self.summons + self.level.enemies:
            if cat.position == position:
                return cat
        return None

    def check_fight_dialogs(self, selected_cat: Cat, selected_enemy: Cat):
        for fightlog in self.level.fightDialogs:
            if (fightlog[0] == selected_cat.id or fightlog[0] == selected_cat.name or fightlog[0] == '*') \
            and (fightlog[1] == selected_enemy.id or fightlog[1] == selected_enemy.name or fightlog[1] == '*'):
                previous_selected_cat_id = self.selectedCatId
                self.selectedCatId = selected_cat.id
                try:
                    dialogs = fightlog[2]()
                finally:
                    self.selectedCatId = previous_selected_cat_id
                for dialog in dialogs:
                    self.add_dialog(dialog)
                self.level.fightDialogs.remove(fightlog)
                break

Menus.install(GameState)
