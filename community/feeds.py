from django.contrib.syndication.views import Feed

from community.models import Question


class LatestQuestionsFeed(Feed):
    title = "SkillHub - Latest Creator Discussions"
    link = "/skill-hub/"
    description = "Recent questions, discussions, and insights from the Ujuzi.Space SkillHub Community."

    def items(self):
        return Question.objects.select_related('author').order_by('-created_at')[:20]

    def item_title(self, item):
        return item.title

    def item_description(self, item):
        return item.content

    def item_pubdate(self, item):
        return item.created_at

    def item_author_name(self, item):
        return item.author.get_full_name() or item.author.username
