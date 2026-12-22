using System.Text.Json;
using CareerBlingo.Api.Data;
using CareerBlingo.Api.Dtos;
using CareerBlingo.Api.Models;
using CareerBlingo.Api.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace CareerBlingo.Api.Controllers;

[Authorize]
[ApiController]
[Route("api/[controller]")]
public class PrepController(AppDbContext db) : ControllerBase
{
    [HttpGet("stories")]
    public async Task<IActionResult> ListStories([FromQuery] string? competency)
    {
        var q = db.StarStories.OrderByDescending(s => s.UpdatedAt).AsQueryable();
        if (!string.IsNullOrWhiteSpace(competency) && competency != "all")
            q = q.Where(s => s.Competency == competency);

        var rows = await q.ToListAsync();
        return Ok(rows.Select(ToStoryResponse));
    }

    [HttpPost("stories")]
    public async Task<IActionResult> CreateStory([FromBody] StarStoryCreateDto dto)
    {
        var story = new StarStory
        {
            Title = dto.Title,
            Competency = dto.Competency,
            Situation = dto.Situation,
            Task = dto.Task,
            Action = dto.Action,
            Result = dto.Result,
            TagsJson = JsonSerializer.Serialize(dto.Tags),
            Confidence = dto.Confidence
        };
        db.StarStories.Add(story);
        await db.SaveChangesAsync();
        return Ok(ToStoryResponse(story));
    }

    [HttpPatch("stories/{id:int}")]
    public async Task<IActionResult> UpdateStory(int id, [FromBody] StarStoryUpdateDto dto)
    {
        var story = await db.StarStories.FirstOrDefaultAsync(s => s.Id == id);
        if (story is null) return NotFound(new { detail = "STAR story not found." });
        if (dto.Confidence.HasValue) story.Confidence = dto.Confidence.Value;
        if (dto.MarkPracticed) story.LastPracticedAt = DateTime.UtcNow;
        story.UpdatedAt = DateTime.UtcNow;
        await db.SaveChangesAsync();
        return Ok(ToStoryResponse(story));
    }

    [HttpDelete("stories/{id:int}")]
    public async Task<IActionResult> DeleteStory(int id)
    {
        var story = await db.StarStories.FirstOrDefaultAsync(s => s.Id == id);
        if (story is null) return NotFound(new { detail = "STAR story not found." });
        db.StarStories.Remove(story);
        await db.SaveChangesAsync();
        return Ok(new { deleted = true, id });
    }

    [HttpGet("problems")]
    public async Task<IActionResult> ListProblems([FromQuery] bool due_only = false)
    {
        var q = db.CodingProblems.OrderBy(p => p.NextReviewAt).AsQueryable();
        if (due_only) q = q.Where(p => p.NextReviewAt <= DateTime.UtcNow);
        var rows = await q.ToListAsync();
        return Ok(rows.Select(ToProblemResponse));
    }

    [HttpPost("problems")]
    public async Task<IActionResult> CreateProblem([FromBody] CodingProblemCreateDto dto)
    {
        var prob = new CodingProblem
        {
            Title = dto.Title,
            Platform = dto.Platform,
            Url = dto.Url,
            Pattern = dto.Pattern,
            Difficulty = dto.Difficulty,
            SolutionNotes = dto.SolutionNotes,
            ComplexityNotes = dto.ComplexityNotes,
            MistakesLog = dto.MistakesLog,
            Confidence = dto.Confidence
        };
        db.CodingProblems.Add(prob);
        await db.SaveChangesAsync();
        return Ok(ToProblemResponse(prob));
    }

    [HttpPost("problems/{id:int}/review")]
    public async Task<IActionResult> ReviewProblem(int id, [FromBody] CodingProblemReviewDto dto)
    {
        var prob = await db.CodingProblems.FirstOrDefaultAsync(p => p.Id == id);
        if (prob is null) return NotFound(new { detail = "Coding problem not found." });

        var now = DateTime.UtcNow;
        var sm2 = SpacedRepetitionService.ComputeSm2(dto.Quality, prob.EaseFactor, prob.IntervalDays, prob.Repetitions, now);
        prob.EaseFactor = sm2.EaseFactor;
        prob.IntervalDays = sm2.IntervalDays;
        prob.Repetitions = sm2.Repetitions;
        prob.NextReviewAt = sm2.NextReviewAt;
        prob.LastReviewedAt = now;
        prob.Confidence = sm2.Confidence;
        if (dto.MistakesLog is not null) prob.MistakesLog = dto.MistakesLog;
        await db.SaveChangesAsync();
        return Ok(ToProblemResponse(prob));
    }

    [HttpDelete("problems/{id:int}")]
    public async Task<IActionResult> DeleteProblem(int id)
    {
        var prob = await db.CodingProblems.FirstOrDefaultAsync(p => p.Id == id);
        if (prob is null) return NotFound(new { detail = "Coding problem not found." });
        db.CodingProblems.Remove(prob);
        await db.SaveChangesAsync();
        return Ok(new { deleted = true, id });
    }

    [HttpGet("rounds")]
    public async Task<IActionResult> ListRounds()
    {
        var rows = await db.InterviewRounds.OrderBy(r => r.ScheduledAt).ToListAsync();
        return Ok(rows.Select(ToRoundResponse));
    }

    [HttpPost("rounds")]
    public async Task<IActionResult> CreateRound([FromBody] InterviewRoundCreateDto dto)
    {
        var rnd = new InterviewRound
        {
            OpportunityId = dto.OpportunityId,
            CompanyName = dto.CompanyName,
            RoundName = dto.RoundName,
            RoundType = dto.RoundType,
            ScheduledAt = dto.ScheduledAt.ToUniversalTime(),
        };
        db.InterviewRounds.Add(rnd);
        await db.SaveChangesAsync();
        return Ok(ToRoundResponse(rnd));
    }

    [HttpGet("rounds/{id:int}/schedule")]
    public async Task<IActionResult> GetSchedule(int id)
    {
        var rnd = await db.InterviewRounds.FirstOrDefaultAsync(r => r.Id == id);
        if (rnd is null) return NotFound(new { detail = "Interview round not found." });

        var now = DateTime.UtcNow;
        int daysUntil = Math.Max(1, (rnd.ScheduledAt.Date - now.Date).Days);
        int planDays = Math.Min(daysUntil, 7);
        var items = new List<object>();

        if (rnd.RoundType is "coding" or "system_design" or "mixed")
        {
            var probs = (await db.CodingProblems.ToListAsync())
                .OrderBy(p => p.NextReviewAt <= now ? 0 : 1)
                .ThenBy(p => p.Confidence)
                .ThenBy(p => p.NextReviewAt)
                .Take(planDays * 2)
                .ToList();

            for (int i = 0; i < probs.Count; i++)
            {
                var p = probs[i];
                int dayNum = (i % planDays) + 1;
                items.Add(new
                {
                    day_label = dayNum == 1 ? "Today" : $"Day {dayNum}",
                    item_type = "coding_problem",
                    item_id = p.Id,
                    title = p.Title,
                    category = $"{p.Pattern} · {p.Difficulty}",
                    confidence = p.Confidence,
                    priority_reason = p.NextReviewAt <= now ? "Due for SM-2 spaced repetition" : "Reinforce pattern before interview"
                });
            }
        }

        if (rnd.RoundType is "behavioral" or "mixed")
        {
            var stories = (await db.StarStories.ToListAsync())
                .OrderBy(s => s.Confidence)
                .ThenBy(s => s.LastPracticedAt ?? DateTime.MinValue)
                .Take(planDays)
                .ToList();

            for (int i = 0; i < stories.Count; i++)
            {
                var s = stories[i];
                int dayNum = (i % planDays) + 1;
                items.Add(new
                {
                    day_label = dayNum == 1 ? "Today" : $"Day {dayNum}",
                    item_type = "star_story",
                    item_id = s.Id,
                    title = s.Title,
                    category = s.Competency,
                    confidence = s.Confidence,
                    priority_reason = s.Confidence <= 3 ? $"Needs practice (confidence {s.Confidence}/5)" : "Keep behavioral story sharp"
                });
            }
        }

        return Ok(new { round = ToRoundResponse(rnd), days_until = daysUntil, items });
    }

    [HttpDelete("rounds/{id:int}")]
    public async Task<IActionResult> DeleteRound(int id)
    {
        var rnd = await db.InterviewRounds.FirstOrDefaultAsync(r => r.Id == id);
        if (rnd is null) return NotFound(new { detail = "Interview round not found." });
        db.InterviewRounds.Remove(rnd);
        await db.SaveChangesAsync();
        return Ok(new { deleted = true, id });
    }

    private static object ToStoryResponse(StarStory s) => new
    {
        id = s.Id, title = s.Title, competency = s.Competency, situation = s.Situation,
        task = s.Task, action = s.Action, result = s.Result,
        tags = JsonSerializer.Deserialize<List<string>>(s.TagsJson) ?? [],
        confidence = s.Confidence, last_practiced_at = s.LastPracticedAt,
        created_at = s.CreatedAt, updated_at = s.UpdatedAt
    };

    private static object ToProblemResponse(CodingProblem p) => new
    {
        id = p.Id, title = p.Title, platform = p.Platform, url = p.Url, pattern = p.Pattern,
        difficulty = p.Difficulty, solution_notes = p.SolutionNotes, complexity_notes = p.ComplexityNotes,
        mistakes_log = p.MistakesLog, confidence = p.Confidence, ease_factor = p.EaseFactor,
        interval_days = p.IntervalDays, repetitions = p.Repetitions,
        next_review_at = p.NextReviewAt, last_reviewed_at = p.LastReviewedAt, created_at = p.CreatedAt
    };

    private static object ToRoundResponse(InterviewRound r) => new
    {
        id = r.Id, opportunity_id = r.OpportunityId, company_name = r.CompanyName,
        round_name = r.RoundName, round_type = r.RoundType, scheduled_at = r.ScheduledAt,
        status = r.Status, notes = r.Notes, created_at = r.CreatedAt
    };
}
