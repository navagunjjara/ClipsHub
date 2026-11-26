#!/usr/bin/env python3
import sys
import argparse
from pathlib import Path
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn

from core.pipeline import VideoClippingPipeline

console = Console()

BANNER = """[bold cyan]
 ╔═══════════════════════════════════════════════════════════╗
 ║         🎬  AI Automated Video Clipping Pipeline          ║
 ║  Turn any long video into viral 9:16 vertical Shorts/Reels ║
 ╚═══════════════════════════════════════════════════════════╝[/bold cyan]
"""

def interactive_wizard():
    """Interactive CLI wizard when no command-line arguments are provided."""
    console.print(BANNER)
    console.print("[bold yellow]No arguments provided. Entering interactive mode:[/bold yellow]\n")

    source = console.input("[bold green]➜ Enter Video URL (YouTube/Twitch) or local file path: [/bold green]").strip()
    if not source:
        console.print("[bold red]Error: Video URL or path cannot be empty.[/bold red]")
        sys.exit(1)

    num_clips_input = console.input("[bold green]➜ Number of clips to generate [default: 3]: [/bold green]").strip()
    num_clips = int(num_clips_input) if num_clips_input.isdigit() else 3

    console.print("\n[bold cyan]Reframing Modes:[/bold cyan]")
    console.print("  [1] [bold]blur_canvas[/bold] (Recommended: 16:9 centered with blurred background)")
    console.print("  [2] [bold]smart_crop[/bold]  (Face-tracking 9:16 vertical crop)")
    console.print("  [3] [bold]center_crop[/bold] (Direct centered 9:16 vertical crop)")
    mode_choice = console.input("[bold green]➜ Choose reframing mode [1/2/3, default 1]: [/bold green]").strip()
    mode_map = {"1": "blur_canvas", "2": "smart_crop", "3": "center_crop"}
    reframing_mode = mode_map.get(mode_choice, "blur_canvas")

    console.print("\n[bold cyan]Video Quality (YouTube-style):[/bold cyan]")
    console.print("  [1] [bold]1080p Premium[/bold] (Enhanced Bitrate - visually lossless)")
    console.print("  [2] [bold]1080p HD[/bold]        (Standard High Definition)")
    console.print("  [3] [bold]720p[/bold]            (Faster processing)")
    console.print("  [4] [bold]480p[/bold]            (Fast preview)")
    qual_choice = console.input("[bold green]➜ Choose quality [1/2/3/4, default 1]: [/bold green]").strip()
    qual_map = {"1": "1080p_premium", "2": "1080p", "3": "720p", "4": "480p"}
    quality = qual_map.get(qual_choice, "1080p_premium")

    captions_choice = console.input("[bold green]➜ Burn styled animated captions into clips? [Y/n]: [/bold green]").strip().lower()
    burn_captions = captions_choice not in ["n", "no"]

    return source, num_clips, reframing_mode, quality, burn_captions

def main():
    parser = argparse.ArgumentParser(
        description="Automated AI Video Clipper: Download, transcribe, detect viral clips, and reframe to 9:16 vertical videos."
    )
    parser.add_argument("--url", "-u", type=str, help="Video URL (YouTube, Twitch, etc.)")
    parser.add_argument("--input", "-i", type=str, help="Local video file path")
    parser.add_argument("--clips", "-c", type=int, default=3, help="Number of viral clips to extract (default: 3)")
    parser.add_argument("--mode", "-m", choices=["cinema_canvas", "blur_canvas", "smart_crop", "split_screen", "center_crop"], default="cinema_canvas",
                        help="Reframing style for 9:16 vertical output (default: cinema_canvas)")
    parser.add_argument("--quality", "-q", choices=["1080p_premium", "1080p", "720p", "480p", "360p", "auto"], default="1080p_premium",
                        help="Video quality profile matching YouTube quality settings (default: 1080p_premium)")
    parser.add_argument("--min-len", type=float, default=15.0, help="Minimum clip duration in seconds (default: 15)")
    parser.add_argument("--max-len", type=float, default=60.0, help="Maximum clip duration in seconds (default: 60)")
    parser.add_argument("--whisper-model", default="base", choices=["tiny", "base", "small", "medium"],
                        help="Whisper model size (default: base)")
    parser.add_argument("--no-captions", action="store_true", help="Disable burning styled subtitles into the clips")
    parser.add_argument("--output-dir", "-o", default="output_clips", help="Directory where final clips will be saved")

    args = parser.parse_args()

    # Determine source and settings
    if not args.url and not args.input:
        # Check if stdin is interactive
        if sys.stdin.isatty():
            source, num_clips, reframing_mode, quality, burn_captions = interactive_wizard()
            min_len, max_len = args.min_len, args.max_len
            whisper_model = args.whisper_model
            output_dir = args.output_dir
        else:
            parser.print_help()
            sys.exit(1)
    else:
        source = args.url or args.input
        num_clips = args.clips
        reframing_mode = args.mode
        quality = args.quality
        burn_captions = not args.no_captions
        min_len, max_len = args.min_len, args.max_len
        whisper_model = args.whisper_model
        output_dir = args.output_dir
        console.print(BANNER)

    console.print(Panel(
        f"[bold]Source:[/bold] {source}\n"
        f"[bold]Clips Count:[/bold] {num_clips}\n"
        f"[bold]Duration Range:[/bold] {min_len}s - {max_len}s\n"
        f"[bold]Reframing Mode:[/bold] {reframing_mode}\n"
        f"[bold]Quality Profile:[/bold] {quality}\n"
        f"[bold]Burn Captions:[/bold] {'Yes' if burn_captions else 'No'}\n"
        f"[bold]Output Folder:[/bold] {output_dir}",
        title="[bold green]Configuration[/bold green]",
        border_style="green"
    ))

    pipeline = VideoClippingPipeline(
        output_dir=output_dir,
        whisper_model=whisper_model,
        min_duration=min_len,
        max_duration=max_len,
        reframing_mode=reframing_mode,
        quality=quality,
        burn_captions=burn_captions
    )

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        console=console
    ) as progress:
        task = progress.add_task("[cyan]Processing video...", total=100)

        def progress_cb(msg: str, pct: float):
            progress.update(task, completed=pct, description=f"[cyan]{msg}")

        result = pipeline.process(source, num_clips=num_clips, progress_callback=progress_cb)

    console.print("\n[bold green]✓ Pipeline completed successfully![/bold green]\n")

    # Display generated clips table
    table = Table(title="Generated 9:16 Vertical Clips", show_header=True, header_style="bold magenta")
    table.add_column("#", style="dim", width=4)
    table.add_column("Clip Title", style="bold white")
    table.add_column("Duration", justify="center")
    table.add_column("Virality Score", justify="center")
    table.add_column("File Path", style="cyan")

    for clip in result["clips"]:
        table.add_row(
            str(clip["clip_number"]),
            clip["title"],
            f"{clip['duration']:.1f}s",
            f"{clip['score']:.1f}",
            clip["file_path"]
        )

    console.print(table)
    console.print(f"\n[bold]Output Directory:[/bold] [underline cyan]{result['output_directory']}[/underline cyan]")
    console.print(f"[bold]Clips Summary:[/bold] [underline cyan]{result['summary_file']}[/underline cyan]\n")

if __name__ == "__main__":
    main()
