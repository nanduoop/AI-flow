import inquirer
from rich.console import Console
from ai_agent import AIAgent
from browser_bot import BrowserBot

console = Console()

def main():
    console.print("\n[bold magenta]═══════════════════════════════════════[/bold magenta]")
    console.print("[bold magenta]   AI Flow Automation — Veo 3 Pipeline  [/bold magenta]")
    console.print("[bold magenta]═══════════════════════════════════════[/bold magenta]\n")

    # 1. Get Inputs
    questions = [
        inquirer.List('orientation',
                      message="Video Orientation",
                      choices=['16:9 Landscape', '9:16 Portrait', '1:1 Square'],
                  ),
        inquirer.List('duration',
                      message="Clip Duration",
                      choices=['4s — Quick cut', '6s — Standard', '8s — Extended'],
                      default='8s — Extended',
                  ),
        inquirer.List('resolution',
                      message="Resolution",
                      choices=['720p', '1080p'],
                      default='1080p',
                  ),
        inquirer.Confirm('audio',
                         message="Enable native audio generation?",
                         default=True,
                  ),
        inquirer.Text('story', message="Story Outline"),
        inquirer.Text('pacing', message="Pacing & Mood (e.g. slow burn, epic crescendo)"),
    ]
    answers = inquirer.prompt(questions)
    
    if not answers:
        return
    
    # Parse settings
    orientation = answers['orientation'].split(' ')[0]  # "16:9"
    duration = answers['duration'].split(' ')[0]         # "8s"
    resolution = answers['resolution']                   # "1080p"
    audio = answers['audio']                              # True/False
    story = answers['story']
    pacing = answers['pacing']
    
    if not story:
        console.print("[red]Story cannot be empty. Exiting.[/red]")
        return
    
    # 2. Generate Scenes via AI (Veo 3 prompt patterns)
    console.print("\n[bold cyan]─── Scene Generation ───[/bold cyan]")
    ai = AIAgent()
    scenes = ai.generate_scenes(story, pacing, orientation, duration=duration, audio=audio)
    
    if not scenes:
        console.print("[red]No scenes generated. Exiting.[/red]")
        return
        
    console.print(f"\n[bold green]Generated {len(scenes)} Scenes:[/bold green]")
    for scene in scenes:
        num = scene.get('scene_number', '?')
        title = scene.get('scene_title', '')
        dur = scene.get('duration_hint', duration)
        audio_hint = scene.get('audio_hint', 'none')
        console.print(f"\n[cyan]Scene {num}: {title}[/cyan] [dim]({dur} | 🔊 {audio_hint})[/dim]")
        console.print(f"  First:  {scene['first_frame_prompt'][:100]}...")
        console.print(f"  Motion: {scene['motion_prompt'][:100]}...")
        console.print(f"  Last:   {scene['last_frame_prompt'][:100]}...")
        
    # 3. Consistency Analysis
    console.print("\n[bold cyan]─── Consistency Check ───[/bold cyan]")
    is_consistent = ai.check_consistency(scenes)
    
    if not is_consistent:
        confirm = inquirer.confirm(
            "Consistency check raised concerns. Proceed anyway?", default=False
        )
        if not confirm:
            console.print("Aborting.")
            return

    # 4. Automate Google Flow via Browser
    console.print("\n[bold magenta]─── Browser Automation ───[/bold magenta]")
    console.print(f"Settings: {orientation} | {duration} | {resolution} | Audio {'ON' if audio else 'OFF'}")
    
    bot = BrowserBot()
    bot.start()
    
    if not bot.navigate_to_flow():
        console.print("[red]Could not open Flow editor. Make sure you're logged in.[/red]")
        bot.close()
        return
    
    for i, scene in enumerate(scenes):
        success = bot.generate_video(
            scene=scene,
            orientation=orientation,
            duration=duration,
            audio=audio,
            resolution=resolution,
        )
        
        if not success:
            console.print(f"[yellow]Scene {scene.get('scene_number', i+1)} had issues. Continuing...[/yellow]")
        
        # Pause between scenes
        if i < len(scenes) - 1:
            console.print("[dim]Pausing 5s before next scene...[/dim]")
            import time
            time.sleep(5)
        
    bot.close()
    
    console.print("\n[bold green]═══════════════════════════════════════[/bold green]")
    console.print("[bold green]   All scenes processed! ✓             [/bold green]")
    console.print("[bold green]═══════════════════════════════════════[/bold green]\n")

if __name__ == "__main__":
    main()
