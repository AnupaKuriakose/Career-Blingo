namespace CareerBlingo.Api.Services;

public record Sm2Result(double EaseFactor, int IntervalDays, int Repetitions, DateTime NextReviewAt, int Confidence);

public static class SpacedRepetitionService
{
    public static Sm2Result ComputeSm2(int quality, double easeFactor = 2.5, int intervalDays = 0, int repetitions = 0, DateTime? now = null)
    {
        int q = Math.Clamp(quality, 0, 5);
        var refNow = now ?? DateTime.UtcNow;

        int newReps;
        int newInterval;
        if (q < 3)
        {
            newReps = 0;
            newInterval = 1;
        }
        else
        {
            newInterval = repetitions switch
            {
                0 => 1,
                1 => 6,
                _ => Math.Max(1, (int)Math.Round(intervalDays * easeFactor))
            };
            newReps = repetitions + 1;
        }

        double newEf = easeFactor + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02));
        newEf = Math.Round(Math.Max(1.3, newEf), 2);
        int confidence = Math.Clamp(q >= 1 ? q : 1, 1, 5);

        return new Sm2Result(newEf, newInterval, newReps, refNow.AddDays(newInterval), confidence);
    }
}
