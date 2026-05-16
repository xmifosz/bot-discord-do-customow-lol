import discord
from discord import app_commands
from discord.ui import Button, View
import sqlite3
import random

# ================== KONFIGURACJA ==================
TOKEN = "MTUwNTI1NTM2NzQ1NjU5MjA3Mg.GNfZQA.9ExhtkyVIg7YtE-VpL6HeLh8PnfLajYG4YfwMY"
GUILD_ID = 1505253586458640536

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)

# Baza danych
conn = sqlite3.connect('ranking.db')
c = conn.cursor()
c.execute('''CREATE TABLE IF NOT EXISTS players 
             (user_id INTEGER PRIMARY KEY, username TEXT, points INTEGER DEFAULT 0, wins INTEGER DEFAULT 0, losses INTEGER DEFAULT 0)''')
conn.commit()

# ================== FUNKCJE RANKINGU ==================
def add_win(user_id, username):
    c.execute("INSERT OR IGNORE INTO players (user_id, username) VALUES (?, ?)", (user_id, username))
    c.execute("UPDATE players SET points = points + 10, wins = wins + 1 WHERE user_id = ?", (user_id,))
    conn.commit()

def add_loss(user_id, username):
    c.execute("INSERT OR IGNORE INTO players (user_id, username) VALUES (?, ?)", (user_id, username))
    c.execute("UPDATE players SET points = points - 10, losses = losses + 1 WHERE user_id = ?", (user_id,))
    conn.commit()

# ================== PANEL ZAPISÓW ==================
class SignupView(View):
    def __init__(self, mode: int):
        super().__init__(timeout=None)
        self.mode = mode          # players per team (2, 3, 4 or 5)
        self.max_players = mode * 2
        self.players = []
        self.reserves = []

    def get_embed(self):
        embed = discord.Embed(title=f"🎮 Panel zapisów {self.mode}v{self.mode} Custom", color=0x00b0f4)
        embed.add_field(name=f"Lista główna ({len(self.players)}/{self.max_players})", 
                       value="\n".join([f"{i+1}. {name}" for i, (_, name) in enumerate(self.players)]) or "Brak graczy", 
                       inline=False)
        if self.reserves:
            embed.add_field(name=f"Rezerwa ({len(self.reserves)})", 
                           value="\n".join([f"{i+1}. {name}" for i, (_, name) in enumerate(self.reserves)]), 
                           inline=False)
        embed.set_footer(text=f"Potrzeba {self.max_players} graczy aby rozpocząć mecz • Klikaj przyciski poniżej")
        return embed

    @discord.ui.button(label="Zapisz się", style=discord.ButtonStyle.green, custom_id="sign_up")
    async def sign_up(self, interaction: discord.Interaction, button: Button):
        user = (interaction.user.id, interaction.user.display_name)
        if user in self.players or user in self.reserves:
            await interaction.response.send_message("Już jesteś zapisany!", ephemeral=True)
            return
        if len(self.players) < self.max_players:
            self.players.append(user)
        else:
            self.reserves.append(user)
        await interaction.response.edit_message(embed=self.get_embed(), view=self)

    @discord.ui.button(label="Wypisz się", style=discord.ButtonStyle.red, custom_id="sign_out")
    async def sign_out(self, interaction: discord.Interaction, button: Button):
        user = (interaction.user.id, interaction.user.display_name)
        if user in self.players:
            self.players.remove(user)
            if self.reserves:
                self.players.append(self.reserves.pop(0))
        elif user in self.reserves:
            self.reserves.remove(user)
        else:
            await interaction.response.send_message("Nie byłeś zapisany.", ephemeral=True)
            return
        await interaction.response.edit_message(embed=self.get_embed(), view=self)

    @discord.ui.button(label="Utwórz mecz", style=discord.ButtonStyle.blurple, custom_id="create_match")
    async def create_match(self, interaction: discord.Interaction, button: Button):
        if len(self.players) < self.max_players:
            await interaction.response.send_message(
                f"Potrzeba minimum {self.max_players} graczy na liście głównej!", ephemeral=True
            )
            return
        shuffled = self.players[:self.max_players]
        random.shuffle(shuffled)
        team1 = shuffled[:self.mode]
        team2 = shuffled[self.mode:self.max_players]
        embed = discord.Embed(title=f"⚔️ Mecz {self.mode}v{self.mode} utworzony!", color=0xff0000)
        embed.add_field(name="🔵 Team Blue", value="\n".join([name for _, name in team1]), inline=True)
        embed.add_field(name="🔴 Team Red", value="\n".join([name for _, name in team2]), inline=True)
        embed.set_footer(text="Użyj przycisków poniżej aby zgłosić wynik")
        view = MatchResultView(team1, team2, self)
        await interaction.response.send_message(embed=embed, view=view)

# ================== ZGŁASZANIE WYNIKU ==================
class MatchResultView(View):
    def __init__(self, team1, team2, signup_view):
        super().__init__(timeout=3600)
        self.team1 = team1
        self.team2 = team2
        self.signup_view = signup_view

    @discord.ui.button(label="Team Blue wygrał", style=discord.ButtonStyle.primary)
    async def blue_wins(self, interaction: discord.Interaction, button: Button):
        await self.process_result(interaction, self.team1, self.team2)

    @discord.ui.button(label="Team Red wygrał", style=discord.ButtonStyle.red)
    async def red_wins(self, interaction: discord.Interaction, button: Button):
        await self.process_result(interaction, self.team2, self.team1)

    async def process_result(self, interaction, winners, losers):
        for uid, name in winners:
            add_win(uid, name)
        for uid, name in losers:
            add_loss(uid, name)
        await interaction.response.send_message("✅ Wynik zapisany! Punkty zostały rozdane.", ephemeral=False)
        self.stop()

# ================== KOMENDY ==================
@tree.command(name="panel", description="Tworzy panel zapisów na mecz")
@app_commands.describe(tryb="Wybierz tryb gry")
@app_commands.choices(tryb=[
    app_commands.Choice(name="1v1", value=1),
    app_commands.Choice(name="2v2", value=2),
    app_commands.Choice(name="3v3", value=3),
    app_commands.Choice(name="4v4", value=4),
    app_commands.Choice(name="5v5", value=5),
])
async def panel(interaction: discord.Interaction, tryb: app_commands.Choice[int]):
    view = SignupView(mode=tryb.value)
    await interaction.response.send_message(embed=view.get_embed(), view=view)

@tree.command(name="resetranking", description="Resetuje cały ranking (tylko admin)")
@app_commands.checks.has_permissions(administrator=True)
async def resetranking(interaction: discord.Interaction):
    c.execute("DELETE FROM players")
    conn.commit()
    await interaction.response.send_message("🗑️ Ranking został zresetowany!", ephemeral=False)

@resetranking.error
async def resetranking_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.MissingPermissions):
        await interaction.response.send_message("❌ Nie masz uprawnień do tej komendy!", ephemeral=True)

@tree.command(name="ranking", description="Pokazuje ranking")
async def ranking(interaction: discord.Interaction):
    c.execute("SELECT username, points, wins, losses FROM players ORDER BY points DESC LIMIT 25")
    players = c.fetchall()
    if not players:
        await interaction.response.send_message("Nikt jeszcze nie grał!", ephemeral=True)
        return
    embed = discord.Embed(title="🏆 Ranking xCustom 5v5", color=0x00ff00)
    desc = ""
    for i, (username, points, wins, losses) in enumerate(players, 1):
        desc += f"`{i:2}.` **{username}** — **{points} pkt** ({wins}W/{losses}L)\n"
    embed.description = desc
    await interaction.response.send_message(embed=embed)

# ================== START ==================
@client.event
async def on_ready():
    guild = discord.Object(id=GUILD_ID)
    tree.copy_global_to(guild=guild)
    await tree.sync(guild=guild)
    print(f'✅ Bot zalogowany jako {client.user}')

client.run(TOKEN)