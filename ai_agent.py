import os
import json
import google.generativeai as genai
from rich.console import Console
from dotenv import load_dotenv

load_dotenv()
console = Console()

# ── Veo 3 Prompt Engineering ─────────────────────────────────────

SCENE_SYSTEM_PROMPT = """You are an expert AI video director and cinematographer working with Google Flow (Veo 3).
Your job is to break down a story into individual video scenes optimised for Veo 3 generation.

CRITICAL PROMPT RULES — read carefully:
1. Every prompt (first_frame_prompt, last_frame_prompt, motion_prompt) MUST be a SINGLE SENTENCE written like a cinematographer's shot note.
2. Each prompt MUST combine these elements in order: subject & action, camera movement, environment & lighting, style & grade.
3. Example of a perfect prompt: "A lone trail runner descends a ridge at golden hour, handheld medium telephoto with gentle parallax, dust motes suspended in warm rim light, naturalistic grade with shallow depth of field."
4. Do NOT write prose paragraphs. Do NOT use bullet points inside prompts. One sentence, densely packed with visual detail.
5. Keep dialogue (if any) to one short line — it must fit within the clip duration.

For each scene you MUST produce:
- scene_number: integer
- scene_title: short descriptive title (3-6 words)
- first_frame_prompt: Single-sentence visual description of the OPENING frame (subject, camera, environment, style)
- last_frame_prompt: Single-sentence visual description of the CLOSING frame showing clear progression
- motion_prompt: Single-sentence describing camera movement and subject action connecting first to last frame
- duration_hint: clip duration — MUST be one of "4s", "6s", or "8s"
- audio_hint: brief direction for native audio generation (e.g. "rain ambience, distant thunder", "footsteps on gravel, wind", "silence", or a single line of dialogue in quotes)

Return ONLY a valid JSON array of scene objects. No markdown, no explanation."""


class AIAgent:
    def __init__(self):
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key or api_key == "your_gemini_api_key_here":
            console.print("[red]Error: GEMINI_API_KEY not found or is default in .env file![/red]")
            console.print("Please set it in your .env file.")
            exit(1)
        
        genai.configure(api_key=api_key)
        # Using gemini-1.5-pro for complex prompting and JSON capabilities
        self.model = genai.GenerativeModel(
            'gemini-1.5-pro',
            generation_config={"response_mime_type": "application/json"},
            system_instruction=SCENE_SYSTEM_PROMPT,
        )
        self.consistency_model = genai.GenerativeModel('gemini-1.5-pro')

    def generate_scenes(self, story: str, pacing: str, orientation: str,
                        duration: str = "8s", audio: bool = True) -> list:
        """Generate scene breakdown using Veo 3 prompt patterns."""
        console.print(f"[cyan]Analyzing story for Veo 3 scene breakdown ({orientation}, {duration}, audio={'ON' if audio else 'OFF'})...[/cyan]")
        
        audio_directive = (
            "ENABLED — include audio_hint for ambient sound, SFX, or short dialogue"
            if audio
            else "DISABLED — set audio_hint to 'none' for all scenes"
        )
        
        user_prompt = f"""VIDEO ORIENTATION: {orientation}
DEFAULT CLIP DURATION: {duration}
AUDIO GENERATION: {audio_directive}

STORY:
{story}

PACING NOTES:
{pacing}

Generate the scenes now as a JSON array."""
        
        try:
            response = self.model.generate_content(user_prompt)
            text = response.text.strip()
            
            # Try direct parse first
            try:
                scenes = json.loads(text)
            except json.JSONDecodeError:
                # Extract JSON from markdown wrapping
                match = __import__("re").search(r'\[[\s\S]*\]', text)
                if match:
                    scenes = json.loads(match.group(0))
                else:
                    raise ValueError(f"Could not parse JSON from response:\n{text[:500]}")
            
            return scenes
        except Exception as e:
            console.print(f"[red]Failed to generate scenes: {e}[/red]")
            return []

    def check_consistency(self, scenes: list) -> bool:
        """Run continuity check across scenes for visual and narrative coherence."""
        console.print("[cyan]Running consistency check across scenes...[/cyan]")
        
        # Briefly check if the transitions between scenes make sense
        scenes_text = json.dumps(scenes, indent=2)
        prompt = f"""You are a professional continuity editor for film and video.
Review the following scenes for visual and narrative consistency.

Check for:
1. Visual continuity — do character appearances, lighting, and environments stay consistent?
2. Narrative flow — does the story progress logically?
3. Pacing — are duration hints appropriate?
4. Prompt quality — do prompts follow the single-sentence cinematographer note format?
5. Audio — are audio_hints appropriate and varied?

SCENES:
{scenes_text}

Respond with exactly 'CONSISTENT' if it looks good, or provide a brief list of issues if it is 'INCONSISTENT'."""
        
        response = self.consistency_model.generate_content(prompt)
        text = response.text.strip()
        
        if text.upper().startswith("CONSISTENT"):
            console.print("[green]Consistency check passed![/green]")
            return True
        else:
            console.print("[yellow]Consistency concerns found:[/yellow]")
            console.print(text)
            return False
