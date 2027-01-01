import React, { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { knowledgeService } from '../../services/knowledgeService';
import { LoadingState, ErrorState } from '../../components/ui/States';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { ChevronRight, Bookmark, BookmarkCheck } from 'lucide-react';
import API from '../../services/api';

import TopicTheory from '../../components/learning/TopicTheory';
import TopicPractice from '../../components/learning/TopicPractice';
import TopicNotes from '../../components/learning/TopicNotes';
import AITeacher from '../../components/learning/AITeacher';

export default function TopicPage() {
  const { topicId } = useParams();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [activeTab, setActiveTab] = useState('Theory');
  const [isBookmarked, setIsBookmarked] = useState(false);
  const [progressMap, setProgressMap] = useState({});
  const [allTopicIds, setAllTopicIds] = useState([]);

  // Fetch topic details
  useEffect(() => {
    const fetchTopic = async () => {
      setLoading(true);
      try {
        const res = await knowledgeService.getTopic(topicId);
        setData(res.data);
        // Bookmark status
        const bkRes = await API.get(`/user-actions/bookmarks/check?entityId=${topicId}&entityType=KnowledgeTopic`);
        setIsBookmarked(bkRes.data?.bookmarked);
      } catch (err) {
        setError(err.response?.data?.message || err.message);
      } finally {
        setLoading(false);
      }
    };
    fetchTopic();
  }, [topicId]);

  // Fetch progress overview (once)
  useEffect(() => {
    const fetchProgress = async () => {
      try {
        const res = await API.get('/learning/dashboard');
        const recent = res.data?.data?.recentTopics || [];
        const map = {};
        recent.forEach((item) => {
          const tid = item.topicId || (item._id ? String(item._id) : null);
          if (tid) map[tid] = { status: item.status, score: item.score };
        });
        setProgressMap(map);
        // Build ordered list of all topics (mirroring LearningPlatform order)
        const tracks = [
          { topics: ["arrays","strings","linked-lists","stack","queue","hashing"] },
          { topics: ["recursion","trees","bst","heaps","graphs"] },
          { topics: ["sorting","binary-search","greedy","backtracking","dynamic-programming"] },
          { topics: ["python-programming","java-programming","javascript-core"] },
          { topics: ["sql-relations","db-indexing","system-design-intro"] }
        ];
        const ids = [];
        tracks.forEach(t => t.topics.forEach(tid => { if (!ids.includes(tid)) ids.push(tid); }));
        setAllTopicIds(ids);
      } catch (e) {
        console.warn('Progress fetch error', e);
      }
    };
    fetchProgress();
  }, []);

  const toggleBookmark = async () => {
    try {
      const res = await API.post('/user-actions/bookmarks/toggle', {
        entityId: topicId,
        entityType: 'KnowledgeTopic',
        title: data?.topic?.title || 'Topic',
        url: `/learning/${topicId}`
      });
      setIsBookmarked(res.data?.bookmarked);
    } catch (err) {
      console.error('Failed to toggle bookmark', err);
    }
  };

  if (loading) return <LoadingState text="Loading Knowledge Engine..." />;
  if (error) return <ErrorState message={error} onRetry={() => window.location.reload()} />;
  if (!data || !data.topic) return <ErrorState message="Topic not found" />;

  const { topic } = data;
  const { lesson, cheatSheet, practiceQuestions } = topic;

  const statusEntry = progressMap[topicId];
  const statusBadge = statusEntry?.status === 'completed'
    ? <Badge className="bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/30">Completed</Badge>
    : statusEntry
      ? <Badge className="bg-primary-500/10 text-primary-600 dark:text-primary-400 border-primary-500/30">In Progress</Badge>
      : <Badge className="bg-surface-2 text-text-muted border-border">Ready to Learn</Badge>;

  const difficultyBadge = (diff) => {
    const classes = diff === 'Hard' ? 'bg-rose-500/10 text-rose-600 dark:text-rose-400 border-rose-500/25'
      : diff === 'Medium' ? 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/25'
      : 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/25';
    return <Badge className={classes}>{diff}</Badge>;
  };

  const prevId = allTopicIds[allTopicIds.indexOf(topicId) - 1] || null;
  const nextId = allTopicIds[allTopicIds.indexOf(topicId) + 1] || null;

  const handleNavigate = (id) => {
    if (id) navigate(`/learning/${id}`);
  };

  return (
    <div className="p-6 md:p-10 max-w-6xl mx-auto space-y-10 pb-32">
      {/* Header */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm text-text-muted font-medium">
            <span>{topic.category}</span>
            <ChevronRight size={14} />
            {topic.subCategory && (<>
              <span>{topic.subCategory}</span>
              <ChevronRight size={14} />
            </>)}
            <span className="text-primary-600 dark:text-primary-400">{topic.title}</span>
          </div>
          <button onClick={toggleBookmark} className="p-2 rounded-full hover:bg-surface-hover transition-colors">
            {isBookmarked ? <BookmarkCheck className="text-primary-600" fill="currentColor" /> : <Bookmark className="text-text-muted" />}
          </button>
        </div>
        <h1 className="text-4xl font-bold tracking-tight">{topic.title}</h1>
        <p className="text-xl text-text-secondary max-w-3xl">{topic.description}</p>
        <div className="flex items-center gap-4 pt-4 border-t border-border">
          <span className="px-3 py-1 bg-surface-hover rounded-full text-sm font-medium border border-border">Difficulty: {topic.difficulty}</span>
          <span className="px-3 py-1 bg-surface-hover rounded-full text-sm font-medium border border-border">{topic.estimatedTimeMinutes} Mins</span>
          {difficultyBadge(topic.difficulty)}
          {statusBadge}
        </div>
        <div className="flex gap-3 mt-4">
          {prevId && <Button variant="outline" onClick={() => handleNavigate(prevId)}>← Previous</Button>}
          {nextId && <Button variant="outline" onClick={() => handleNavigate(nextId)}>Next →</Button>}
        </div>
      </div>

      {/* Tabs Navigation */}
      <div className="border-b border-border flex overflow-x-auto no-scrollbar">
        {['Theory','Practice','Notes'].map((tab) => (
          <button key={tab}
            onClick={() => setActiveTab(tab)}
            className={`whitespace-nowrap px-6 py-3 font-medium text-sm transition-colors border-b-2 ${activeTab===tab ? 'border-primary-600 text-primary-600' : 'border-transparent text-text-muted hover:text-text-primary hover:bg-surface-hover'}`}
          >{tab}</button>
        ))}
      </div>

      {/* Tab Content */}
      <div className="mt-8">
        {activeTab === 'Theory' && <TopicTheory lesson={lesson} cheatSheet={cheatSheet} />}
        {activeTab === 'Practice' && <TopicPractice questions={practiceQuestions} />}
        {activeTab === 'Notes' && <TopicNotes topicId={topicId} />}
      </div>

      {/* Embedded AI Learning Tutor */}
      <AITeacher topicId={topicId} topicTitle={lesson?.title || topicId} />
    </div>
  );
}
