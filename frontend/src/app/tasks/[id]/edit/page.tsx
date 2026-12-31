"use client";
import { TaskForm } from "@/components/TaskForm";
import { useParams } from "next/navigation";
export default function EditTaskPage() { const { id } = useParams<{ id: string }>(); return <TaskForm taskId={id} />; }
